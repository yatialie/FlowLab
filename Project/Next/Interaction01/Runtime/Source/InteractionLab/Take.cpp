#include "InteractionMode.h"
#include "Components/PoseableMeshComponent.h"
#include "Misc/FileHelper.h"
#include "Serialization/MemoryReader.h"
#include "Serialization/JsonSerializer.h"

namespace InteractionLoad {
using Document = TSharedPtr<FJsonObject>;
using Row = TArray<TSharedPtr<FJsonValue>>;

bool Array(const Document& D, const TCHAR* Key, const Row*& Out, int32 Count) {
    return D->TryGetArrayField(Key, Out) && Out->Num() == Count;
}
bool Numbers(const Row& Input, double* Out, int32 Count) {
    if (Input.Num() != Count) return false;
    for (int i=0; i<Count; ++i) {
        if (Input[i]->Type != EJson::Number || !Input[i]->TryGetNumber(Out[i]) || !FMath::IsFinite(Out[i]))
            return false;
    }
    return true;
}
bool Rigid(const Row& Input, FTransform& Transform) {
    double v[7];
    if (!Numbers(Input, v, 7)) return false;
    FQuat q(v[3],v[4],v[5],v[6]);
    if (FMath::Abs(q.SizeSquared()-1) > .005) return false;
    Transform = FTransform(q.GetNormalized(), FVector(v[0],v[1],v[2]));
    return true;
}
}

bool FInteractionTake::Load(const FString& Path, UPoseableMeshComponent* Skin, FString& Problem) {
    using namespace InteractionLoad;
    FString text, status, space, file, shape;
    Document root;
    Problem = TEXT("Invalid clip manifest");
    if (!FFileHelper::LoadFileToString(text,*Path) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(text),root) || !root.IsValid()) return false;
    const Document *rig=nullptr, *obj=nullptr, *hands=nullptr, *controls=nullptr;
    int32 n=0, version=0;
    if (!root->TryGetNumberField(TEXT("version"),version) || version!=1 ||
        !root->TryGetStringField(TEXT("status"),status) || !(status==TEXT("ok") || status==TEXT("partial")) ||
        !root->TryGetNumberField(TEXT("frames"),n) || n<1 ||
        !root->TryGetNumberField(TEXT("fps"),Fps) || !FMath::IsFinite(Fps) || Fps<=0 || Fps>480 ||
        !root->TryGetObjectField(TEXT("rig"),rig) || !root->TryGetObjectField(TEXT("object"),obj) ||
        !root->TryGetObjectField(TEXT("hands"),hands) || !root->TryGetObjectField(TEXT("controls"),controls) ||
        !(*rig)->TryGetStringField(TEXT("space"),space) || space!=TEXT("world") ||
        !(*rig)->TryGetStringField(TEXT("ahp"),file) || file!=TEXT("Performance.ahp")) return false;
    Partial = status==TEXT("partial");
    if (root->HasField(TEXT("support"))) {
        Problem = TEXT("Expected a world-space unit support normal, cm offset and evidence source");
        const Document* support=nullptr;
        const Row* normal=nullptr;
        double axis[3];
        if (!root->TryGetObjectField(TEXT("support"),support) ||
            !Array(*support,TEXT("normal"),normal,3) || !Numbers(*normal,axis,3) ||
            !(*support)->TryGetNumberField(TEXT("offset_cm"),SupportOffset) || !FMath::IsFinite(SupportOffset) ||
            !(*support)->TryGetStringField(TEXT("source"),SupportSource) ||
            (SupportSource!=TEXT("estimated") && SupportSource!=TEXT("provided"))) return false;
        SupportNormal=FVector(axis[0],axis[1],axis[2]);
        const double norm=SupportNormal.Size();
        if (FMath::Abs(norm-1.)>.0001) return false;
        SupportNormal/=norm;
        SupportOffset/=norm;
    }
    Problem = TEXT("Invalid target geometry");
    const Row *size=nullptr,*color=nullptr,*poses=nullptr,*visible=nullptr,*owners=nullptr,*left=nullptr,*right=nullptr,*gates=nullptr;
    double d[3], c[3];
    if (!(*obj)->TryGetStringField(TEXT("shape"),shape) || !(shape==TEXT("box") || shape==TEXT("cylinder")) ||
        !Array(*obj,TEXT("size_cm"),size,3) || !Numbers(*size,d,3) ||
        !Array(*obj,TEXT("color"),color,3) || !Numbers(*color,c,3)) return false;
    for (int i=0;i<3;i++)
        if (d[i]<=0 || c[i]<0 || c[i]>255 || c[i]!=FMath::FloorToDouble(c[i])) return false;
    Cylinder = shape==TEXT("cylinder");
    Size = FVector(d[0],d[1],d[2]);
    Color = FColor(uint8(c[0]),uint8(c[1]),uint8(c[2]));
    Problem = TEXT("Track lengths or controls missing");
    if (!Array(*obj,TEXT("pose"),poses,n) || !Array(*obj,TEXT("visible"),visible,n) ||
        !Array(*obj,TEXT("owner"),owners,n) || !Array(*hands,TEXT("L"),left,n) ||
        !Array(*hands,TEXT("R"),right,n) || !(*controls)->TryGetArrayField(TEXT("wait_frames"),gates)) return false;
    Samples.SetNum(n);
    for (int f=0;f<n;f++) {
        Problem = FString::Printf(TEXT("Invalid pose or ownership at frame %d"),f);
        auto& sample=Samples[f];
        const Row* pose=nullptr;
        bool l=false,r=false;
        if (!(*poses)[f]->TryGetArray(pose) || !Rigid(*pose,sample.Prop) ||
            !(*visible)[f]->TryGetBool(sample.Visible) || !(*left)[f]->TryGetBool(l) || !(*right)[f]->TryGetBool(r)) return false;
        sample.Hands = (l?1:0) | (r?2:0);
        if (!(*owners)[f]->IsNull()) {
            FString owner;
            if (!(*owners)[f]->TryGetString(owner)) return false;
            if (owner==TEXT("L")) sample.Owner=1;
            else if (owner==TEXT("R")) sample.Owner=2;
            else if (owner==TEXT("LR")) sample.Owner=3;
            else return false;
            if (!sample.Visible || (sample.Hands & sample.Owner)!=sample.Owner) return false;
        }
    }
    int prev=-1;
    Problem = TEXT("Gate indices must be ascending, unique and in the clip");
    for (auto& gate:*gates) {
        double index=0;
        if (!gate->TryGetNumber(index) || index<0 || index>=n || index<=prev || index!=FMath::FloorToDouble(index)) return false;
        prev=int(index);
        Samples[prev].Gate=true;
    }
    Problem = TEXT("AHP1 header, length or clock mismatch");
    TArray<uint8> bytes;
    if (!FFileHelper::LoadFileToArray(bytes,*(FPaths::GetPath(Path)/file)) || bytes.Num()<32) return false;
    FMemoryReader in(bytes);
    int32 magic,ver,frames,count;
    float fps,fov,aspect,pad;
    in<<magic<<ver<<frames<<count<<fps<<fov<<aspect<<pad;
    if (magic!=0x31504841 || ver!=1 || count!=66 || frames!=n || !FMath::IsFinite(fps) ||
        FMath::Abs(Fps-fps)>FMath::Max(0.00001,Fps*0.000001) || 32LL*(count+1)+int64(n)*(count*28+4)!=bytes.Num()) return false;
    Problem = TEXT("Cannot map AHP1 to local hand rig");
    for (int i=0;i<count;i++) {
        ANSICHAR name[33]={};
        in.Serialize(name,32);
        FName tag(ANSI_TO_TCHAR(name));
        int32 k=Skin->GetBoneIndex(tag);
        if (k<0 || Bones.Contains(k)) return false;
        Names.Add(tag);
        Bones.Add(k);
    }
    for (auto node:Names) Parent.Add(Names.IndexOfByKey(Skin->GetParentBone(node)));
    for (const TCHAR* tag:{TEXT("forearm_L"),TEXT("forearm_R"),TEXT("wrist_L"),TEXT("wrist_R")})
        if (!Names.Contains(FName(tag))) return false;
    Problem = TEXT("Invalid AHP1 skeletal transforms");
    Local.Reserve(n*count);
    for (int f=0;f<n;f++) {
        in<<Samples[f].Risk;
        if (!FMath::IsFinite(Samples[f].Risk)) return false;
        for (int i=0;i<count;i++) {
            float a[7];
            in.Serialize(a,28);
            for (auto v:a) if (!FMath::IsFinite(v)) return false;
            FQuat q(a[3],a[4],a[5],a[6]);
            if (FMath::Abs(q.SizeSquared()-1)>.005) return false;
            Local.Emplace(q.GetNormalized(),FVector(a[0],a[1],a[2]));
        }
    }
    return !in.IsError();
}

FTransform FInteractionTake::Global(int32 Frame, int32 Bone) const {
    // FK is for framing only. The poseable mesh receives the untouched parent-local AHP samples.
    FTransform result=FTransform::Identity;
    for (int b=Bone;b>=0;b=Parent[b]) result=result*Local[Frame*Bones.Num()+b];
    return result;
}

double FInteractionTake::Clearance(const FTransform& Target) const {
    const FVector h=Target.InverseTransformVectorNoScale(SupportNormal)*Size*.5;
    double radius=FMath::Abs(h.Z)+(Cylinder?FMath::Sqrt(h.X*h.X+h.Y*h.Y):FMath::Abs(h.X)+FMath::Abs(h.Y));
    return Target.GetLocation().Dot(SupportNormal)-SupportOffset-radius;
}
