#include "CupMode.h"
#include "Modules/ModuleManager.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Components/PoseableMeshComponent.h"
#include "ProceduralMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "UnrealClient.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/MemoryReader.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, CupLab, "CupLab");

namespace Cup {
constexpr double End=1.70,Lock=0.96;
double Ease(double x){ x=FMath::Clamp(x,0.,1.);return x*x*(3.-2.*x); }
constexpr auto FileFormat=FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM;
FString XYZ(FVector v){return FString::Printf(TEXT("%.7f,%.7f,%.7f"),v.X,v.Y,v.Z);}
FString XYZW(FQuat q){return FString::Printf(TEXT("%.7f,%.7f,%.7f,%.7f"),q.X,q.Y,q.Z,q.W);}
}
ACupMode::ACupMode() {
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PrePhysics;
    DefaultPawnClass=nullptr;
    HUDClass=ACupHUD::StaticClass();
}
bool ACupMode::ReadClip(const FString& Path,FCupClip& Out){
    TArray<uint8> bytes;
    if(!FFileHelper::LoadFileToArray(bytes,*Path)||bytes.Num()<32)return false;
    FMemoryReader in(bytes);
    uint32 magic=0,ver=0;int32 frames=0,count=0;float rate=0,fov=0,ar=0,pad=0;
    in<<magic<<ver<<frames<<count<<rate<<fov<<ar<<pad;
    if(magic!=0x31504841||ver!=1||frames<2||count!=66||
        int64(frames)*(count*28+4)+32*(count+1)!=bytes.Num())return false;
    if(!FMath::IsFinite(rate)||rate<1||rate>240)return false;
    Out.Frames=frames;Out.Fps=rate;
    for(int i=0;i<count;i++){
        ANSICHAR name[33]={};in.Serialize(name,32);
        FName tag(ANSI_TO_TCHAR(name));
        int k=Rig->GetBoneIndex(tag);if(k<0||Out.Bones.Contains(k))return false;
        Out.Bones.Add(k);Out.Names.Add(tag);
    }
    for(int t=0;t<frames;t++){
        float quality;in<<quality;
        for(int i=0;i<count;i++){
            float a[7];in.Serialize(a,28);
            for(auto x:a)if(!FMath::IsFinite(x))return false;
            FQuat q(a[3],a[4],a[5],a[6]);
            if(FMath::Abs(q.SizeSquared()-1)>.005)return false;
            Out.Poses.Emplace(q.GetNormalized(),FVector(a[0],a[1],a[2]));
        }
    }
    UE_LOG(LogTemp,Display,TEXT("O1 clip %s frames=%d bones=%d"),*Path,frames,count);
    return !in.IsError();
}
bool ACupMode::ReadMotion(const FString& Path){
    TArray<FString> lines;
    if(!FFileHelper::LoadFileToStringArray(lines,*Path)||lines.Num()<3)return false;
    for(int i=1;i<lines.Num();i++){
        TArray<FString> fields;lines[i].ParseIntoArray(fields,TEXT(","),false);
        if(fields.Num()!=14||FCString::Atoi(*fields[0])!=i-1)return false;
        auto num=[&](int j){return FCString::Atod(*fields[j]);};
        FCupMotion f;f.Sensor=int(num(2));f.Valid=int(num(3));f.Depth=int(num(4));f.Phase=int(num(5));f.Grip=num(6);
        FQuat q(num(10),num(11),num(12),num(13));
        FVector x(num(7),num(8),num(9));
        if(q.ContainsNaN()||x.ContainsNaN()||FMath::Abs(q.SizeSquared()-1)>.01||!FMath::IsFinite(f.Grip))return false;
        f.Delta=FTransform(q.GetNormalized(),x);
        Motion.Add(f);
    }
    return true;
}
void ACupMode::StartPlay(){
    Super::StartPlay();
    SetActorHiddenInGame(false);
    const auto* cmd=FCommandLine::Get();
    bFilm=FParse::Value(cmd,TEXT("CupProof="),ProofDir);
    bReplay=FParse::Param(cmd,TEXT("FromS2"));
    bHUD=!FParse::Param(cmd,TEXT("NoCupHUD"));
    bLeft=!bReplay&&FParse::Param(cmd,TEXT("CupLeft"));
    FParse::Value(cmd,TEXT("CupView="),View);View=FMath::Clamp(View,0,2);
    FParse::Value(cmd,TEXT("CupStep="),Stride);Stride=FMath::Clamp(Stride,1,60);
    Stage=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("../.."));
    DataDir=Stage/(bReplay?TEXT("Grip/S2A"):TEXT("Grip/R01"));FParse::Value(cmd,TEXT("CupData="),DataDir);
    FString csv=DataDir/TEXT("S2Motion.csv");FParse::Value(cmd,TEXT("CupMotion="),csv);
    ACameraActor* cam=GetWorld()->SpawnActor<ACameraActor>();
    Lens=cam->GetCameraComponent();Lens->bConstrainAspectRatio=false;
    auto* pc=GetWorld()->GetFirstPlayerController();
    if(pc){pc->bAutoManageActiveCameraTarget=false;pc->SetViewTarget(cam);}
    Rig=NewObject<UPoseableMeshComponent>(this,TEXT("Performer"));AddInstanceComponent(Rig);
    Rig->SetMobility(EComponentMobility::Movable);Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    auto* skin=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Watch/SK_Contour8.SK_Contour8"));
    if(skin)Rig->SetSkinnedAssetAndUpdate(skin,true);
    Rig->SetBoundsScale(18);Rig->SetCastShadow(true);
    Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Rig->RegisterComponent();Rig->AddTickPrerequisiteActor(this);
    auto file=[this](int i){
        if(bReplay)return DataDir/(i?TEXT("S2A_Small.ahp"):TEXT("S2A_Normal.ahp"));
        return DataDir/(bLeft?(i?TEXT("LSmall.ahp"):TEXT("LNormal.ahp")):(i?TEXT("Small.ahp"):TEXT("Normal.ahp")));
    };
    if(!skin)Fail=TEXT("SK_Contour8 missing");
    else if(!ReadClip(file(0),Clip[0]))Fail=TEXT("AHP unavailable: ")+file(0);
    else if(!ReadClip(file(1),Clip[1]))Fail=TEXT("AHP unavailable: ")+file(1);
    else if(bReplay&&!ReadMotion(csv))Fail=TEXT("Invalid motion CSV: ")+csv;
    else if(bReplay&&(Clip[0].Frames!=Motion.Num()||Clip[1].Frames!=Motion.Num()||Clip[1].Fps!=Clip[0].Fps))Fail=TEXT("S2 timebase mismatch");
    if(!Fail.IsEmpty()){
        UE_LOG(LogTemp,Error,TEXT("O1 %s"),*Fail);FPlatformMisc::RequestExit(false);return;
    }
    Arrange();Change(FParse::Param(cmd,TEXT("SmallCup"))?1:0);
    bReady=true;Frames=bReplay?Motion.Num():284;
    FParse::Value(cmd,TEXT("CupFrames="),Frames);Frames=FMath::Clamp(Frames,1,bReplay?Motion.Num():284);
    if(bFilm){
        IFileManager::Get().MakeDirectory(*ProofDir,true);
        if(IFileManager::Get().FileExists(*(ProofDir/TEXT("runtime.csv")))){UE_LOG(LogTemp,Error,TEXT("O1 new folder required"));FPlatformMisc::RequestExit(false);return;}
        UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&ACupMode::Screenshot);
        FString header=TEXT("frame,clock_s,slot,phase,paused,view,key,progress,grip,attached,attach_delta_mm,cx,cy,cz,cqx,cqy,cqz,cqw,wx,wy,wz,wqx,wqy,wqz,wqw,relx,rely,relz,relqx,relqy,relqz,relqw,eye_x,eye_y,eye_z,sensor,valid,depth\n");
        FFileHelper::SaveStringToFile(header,*(ProofDir/TEXT("runtime.csv")),Cup::FileFormat);
        FString names;for(auto name:Clip[Slot].Names)names+=name.ToString()+TEXT("\n");
        FFileHelper::SaveStringToFile(names,*(ProofDir/TEXT("bones.txt")),Cup::FileFormat);
    }
    UE_LOG(LogTemp,Display,TEXT("O1 READY mode=%s side=%s slot=%d frames=%d"),bReplay?TEXT("S2"):TEXT("scripted"),bLeft?TEXT("left"):TEXT("right"),Slot,Frames);
    Show();
}
void ACupMode::Change(int32 NewSlot){
    Slot=NewSlot;
    const bool offset=FParse::Param(FCommandLine::Get(),TEXT("OffsetCup"))||(!bReplay&&Slot==1);
    Base=offset?FVector(3.5,5,0):FVector::ZeroVector;
    for(int i=0;i<2;i++){Cups[i]->SetVisibility(i==Slot);Cups[i]->SetHiddenInGame(i!=Slot);}
    Clock=0;Phase=0;Step=0;bPaused=false;bAttached=false;HoldingSeconds=0;
}
void ACupMode::Camera(){
    const double hand=bLeft?-1:1;
    FVector center=FVector(-2,0,9.3);
    const FVector raised=Cups[Slot]->GetComponentLocation()-Base;
    FVector eye(-47,-4*hand,37.5);
    double fov=52.;
    if(View==1){eye=FVector(-9,-43*hand,16);fov=51.;}
    if(View==2){eye=FVector(26,14*hand,30);fov=56.;}
    center+=raised*.88;
    auto r=(center-eye).Rotation();r.Yaw+=Yaw;r.Pitch=FMath::Clamp(r.Pitch+Pitch,-85.,85.);
    Lens->GetOwner()->SetActorLocationAndRotation(eye,r);Lens->SetFieldOfView(fov*Zoom);
}
void ACupMode::Show(){
    double hand=bLeft?-1:1;
    FTransform carrier(FQuat::Identity,Base);
    bool locked=false;
    if(bReplay){
        double t=FMath::Clamp(bFilm?double(FMath::Max(0,Shot)):Clock*Clip[Slot].Fps,0.,double(Motion.Num()-1));
        int a=FMath::FloorToInt(t),b=FMath::Min(Motion.Num()-1,a+1);double u=t-a;
        SourceFrame=FMath::RoundToInt(t);
        const auto& sample=Motion[SourceFrame];Phase=sample.Phase;Alpha=FMath::Lerp(Motion[a].Grip,Motion[b].Grip,u);
        carrier.Blend(Motion[a].Delta,Motion[b].Delta,u);
        carrier.AddToTranslation(Base);
        locked=Phase==2;
        Gap=0;
    } else {
        double lift=Cup::Ease((Clock-Cup::Lock)/(Cup::End-Cup::Lock));
        locked=Clock>=Cup::Lock;
        Alpha=Cup::Ease((Clock-.56)/.34);
        Gap=1-Cup::Ease(Clock/.64);
        carrier.AddToTranslation(FVector(-8.5*lift,hand*1.1*lift,10.*lift+1.15*sin(lift*3.14159265)));
        carrier.SetRotation(FRotator(1.5*lift,-hand*7.*lift,hand*2.*lift).Quaternion());
        if(Phase==2)HoldingSeconds=FMath::Max(0.,HoldingSeconds);
    }
    auto& clip=Clip[Slot];double f=bReplay?double(SourceFrame):FMath::Clamp(Alpha,0.,1.)*(clip.Frames-1);
    int a=FMath::FloorToInt(f),b=FMath::Min(clip.Frames-1,a+1);
    for(int j=0;j<clip.Bones.Num();j++){
        FTransform q;q.Blend(clip.Poses[a*clip.Bones.Num()+j],clip.Poses[b*clip.Bones.Num()+j],float(f-a));
        Rig->BoneSpaceTransforms[clip.Bones[j]]=q;
    }
    FTransform handPose=carrier;
    handPose.AddToTranslation(FVector(-13.*Gap,hand*12.5*Gap,2.4*Gap+1.3*sin(Gap*3.14159265)));
    Rig->SetWorldTransform(handPose);
    Rig->MarkRefreshTransformDirty();Rig->RefreshBoneTransforms();
    auto wrist=Rig->GetSocketTransform(bLeft?TEXT("wrist_L"):TEXT("wrist_R"));
    auto* cup=Cups[Slot];
    // Record the actual wrist/cup relationship once. The held object is subsequently wrist driven.
    AttachDelta=0;
    if(locked&&!bAttached){
        Relative=carrier.GetRelativeTransform(wrist);
        AttachDelta=FVector::Distance((Relative*wrist).GetLocation(),cup->GetComponentLocation())*10;
    }
    cup->SetWorldTransform(locked?Relative*wrist:carrier);
    bAttached=locked;
    Camera();
}
void ACupMode::Act(const FKey& key){
    Event=key.ToString();
    if(key==EKeys::V)View=(View+1)%3;
    else if(key==EKeys::SpaceBar)bPaused=!bPaused;
    else if(key==EKeys::H)bHUD=!bHUD;
    else if(key==EKeys::R)Change(Slot);
    else if(key==EKeys::Home){Yaw=Pitch=0;Zoom=1.;View=0;}
    else if(key==EKeys::One||key==EKeys::Two){
        if(!bAttached&&Phase==0&&!bReplay)Change(key==EKeys::One?0:1);
        else Event+=TEXT("_ignored");
    } else if(key==EKeys::E){
        if(bReplay||bPaused||(Phase!=0&&Phase!=2))Event+=TEXT("_ignored");
        else if(Phase==0)Phase=1;else Phase=3;
    }
    UE_LOG(LogTemp,Display,TEXT("O1 input %s step=%d phase=%d"),*Event,Shot,Phase);
}
void ACupMode::Script(){
    if(bReplay)return;
    switch(Shot){
        case 8:case 15:case 74:case 113:case 126:case 173:case 231:Act(EKeys::E);break;
        case 65:case 90:case 102: Act(EKeys::V);break;
        case 70:case 82: Act(EKeys::SpaceBar);break;
        case 88:Act(EKeys::Two);break;
    }
}
void ACupMode::Tick(float Dt){
    Super::Tick(Dt);if(!bReady||bDone)return;
    auto* pc=GetWorld()->GetFirstPlayerController();if(!pc)return;
    Event=TEXT("-");
    if(bFilm){
        if(Shot>=0&&Shot!=Written&&Shot%Stride==0){FScreenshotRequest::RequestScreenshot(false);return;}
        if(++Shot>=Frames){
            bDone=true;
            FFileHelper::SaveArrayToFile(Proof,*(ProofDir/TEXT("UE-pose.bin")));
            UE_LOG(LogTemp,Display,TEXT("O1 DONE frames=%d"),Frames);
            FPlatformMisc::RequestExit(false);return;
        }
        if(Shot<0)return;
        Script();
        Dt=1.f/30;
    }else{
        if(pc->WasInputKeyJustPressed(EKeys::Escape)){bDone=true;FPlatformMisc::RequestExit(false);return;}
        for(auto key:{EKeys::V,EKeys::E,EKeys::One,EKeys::Two,EKeys::R,EKeys::H,EKeys::SpaceBar,EKeys::Home})if(pc->WasInputKeyJustPressed(key))Act(key);
        if(pc->IsInputKeyDown(EKeys::RightMouseButton)){
            float dx=0,dy=0;pc->GetInputMouseDelta(dx,dy);Yaw=FMath::Clamp(Yaw+.12*dx,-46.,46.);Pitch=FMath::Clamp(Pitch+.12*dy,-32.,32.);
        }
        if(pc->IsInputKeyDown(EKeys::MouseScrollUp))Zoom=FMath::Max(.52,Zoom-.06);
        if(pc->IsInputKeyDown(EKeys::MouseScrollDown))Zoom=FMath::Min(1.42,Zoom+.06);
    }
    if(!bPaused){
        if(bReplay)Clock=bFilm?Shot/Clip[Slot].Fps:FMath::Fmod(Clock+Dt,Motion.Num()/Clip[Slot].Fps);
        else if(Phase==1){Clock=FMath::Min(Cup::End,Clock+Dt);if(Clock>=Cup::End){Phase=2;HoldingSeconds=0;}}
        else if(Phase==2)HoldingSeconds+=Dt;
        else if(Phase==3){Clock=FMath::Max(0.,Clock-Dt);if(Clock<=0)Phase=0;}
    }
    Show();
    if(bFilm){Record();if(Shot%Stride==0)FScreenshotRequest::RequestScreenshot(false);}
}
void ACupHUD::DrawHUD(){
    Super::DrawHUD();
    auto* m=GetWorld()->GetAuthGameMode<ACupMode>();
    if(!m||!m->bReady||!Canvas||!m->bHUD)return;
    const float w=Canvas->SizeX,h=Canvas->SizeY,s=FMath::Max(.7f,w/1520.f);
    FLinearColor mint(.29f,.96f,.79f),text(.93f,.96f,.98f),bg(.006f,.013f,.02f,.92f);
    auto line=[&](const FString& label,float x,float y,float size,FLinearColor color){DrawText(label,color,x,y,GEngine->GetMediumFont(),size*s,false);};
    const TCHAR* angles[]={TEXT("POV"),TEXT("SIDE"),TEXT("REVERSE")};
    const TCHAR* act[]={TEXT("READY"),TEXT("REACH"),TEXT("HOLD"),TEXT("RETURN"),TEXT("DONE")};
    const TCHAR* live[]={TEXT("APPROACH"),TEXT("GRASP"),TEXT("CARRY"),TEXT("RELEASE"),TEXT("REST")};
    FString state=m->bPaused?TEXT("PAUSED"):(m->bReplay?live[FMath::Clamp(m->Phase,0,4)]:act[m->Phase]);
    if(m->bReplay&&m->Phase<0)state=TEXT("UNKNOWN");
    if(!m->bPaused&&!m->bReplay&&m->Phase!=2&&m->bAttached)state=m->Phase==1?TEXT("LIFT"):TEXT("LOWER");
    DrawRect(bg,24*s,23*s,333*s,47*s);
    DrawRect(mint,24*s,23*s,3*s,47*s);
    line(m->bReplay?TEXT("FLOWLAB    /    RETARGET    /    S2"):TEXT("FLOWLAB    /    INTERACTION    /    R1"),40*s,28*s,.81f,text);
    line(FString::Printf(TEXT("%s    %s    %s    %s"),angles[m->View],m->Slot?TEXT("80%"):TEXT("100%"),m->bLeft?TEXT("L"):TEXT("R"),*state),40*s,46*s,.88f,mint);
    const FString controls=m->bReplay?TEXT("SPACE   Pause       V   Camera       R   Replay       H   Hide       ESC   Exit"):
        TEXT("E   Pick up / Put down       V   Camera       1 / 2   Size       SPACE   Pause       R   Reset       H   Hide       ESC   Exit");
    DrawRect(bg,24*s,h-65*s,(m->bReplay?560:860)*s,38*s);line(controls,40*s,h-56*s,.87f,text);
}
