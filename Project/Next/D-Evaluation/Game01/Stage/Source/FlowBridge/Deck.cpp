// Game01. Only the private review player consumes this list. Units are cm.
#include "FlowBridge.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Materials/MaterialInterface.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"

bool AFlowReviewMode::NextTest(){
    if (++Entry>=Tests.Num()) return false;
    TArray<FString> V;
    Tests[Entry].ParseIntoArray(V,TEXT("|"),false);
    if(V.Num()!=10 || !Eyes || !Rig) return false;
    // destination|asset|frames|source/candidate|view|yaw|x|y|distance|height
    Destination=V[0];
    Take=LoadObject<UAnimSequence>(nullptr,*V[1]);
    if(!Take) return false;
    Count=FCString::Atoi(*V[2]);Rate=30.;Frame=-15;Recorded=-1;Dark=0;
    bool Original=V[3]==TEXT("source");
    Hands=V[4]!=TEXT("body");
    MaskHands=Hands&&!Original;
    if(Count<=0 || (Count-1)/Rate>Take->GetPlayLength()+.002) return false;
    IFileManager::Get().MakeDirectory(*Destination,true);
    UE_LOG(LogTemp,Display,TEXT("G01 %s frames=%d seconds=%.4f source=%d"),*Take->GetPathName(),Count,Take->GetPlayLength(),int(Original));
    // All changes below are in the -game process. No package is saved.
    Take->bEnableRootMotion=false;
    Take->bForceRootLock=false;
    Rig->SetMobility(EComponentMobility::Movable);
    Rig->SetDisablePostProcessBlueprint(true);
    Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Rig->SetForcedLOD(1);Rig->SetBoundsScale(15.f);
    Rig->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Rig->SetAnimation(Take);Rig->SetPlayRate(0.f);
    Rig->AddTickPrerequisiteActor(this);
    Rig->SetWorldLocationAndRotation(FVector(FCString::Atod(*V[6]),FCString::Atod(*V[7]),0.),FRotator(0,FCString::Atod(*V[5]),0));
    for(const TCHAR* Key:{TEXT("upperarm_l"),TEXT("upperarm_r"),TEXT("neck_01"),TEXT("thigh_l"),TEXT("thigh_r")})
        if(Rig->IsBoneHiddenByName(Key)) Rig->UnHideBoneByName(Key);
    Rig->SetCastShadow(!Hands);Rig->EmptyOverrideMaterials();
    if(Prop) {Prop->DestroyComponent();Prop=nullptr;}
    if(Hands){
        for(const TCHAR* Key:{TEXT("neck_01"),TEXT("thigh_l"),TEXT("thigh_r")})
            Rig->HideBoneByName(Key,EPhysBodyOp::PBO_None);
        auto* Skin=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Watch/M_Skin04.M_Skin04"));
        if(!Skin)return false;
        for(int32 k=0;k<Rig->GetNumMaterials();k++)Rig->SetMaterial(k,Skin);
        if(Original){
            auto* Mesh=LoadObject<UStaticMesh>(nullptr,V[4]==TEXT("Rifle")?
               TEXT("/Game/Weapons/Rifle/Meshes/SM_Rifle.SM_Rifle"):TEXT("/Game/Weapons/Pistol/Meshes/SM_Pistol.SM_Pistol"));
            if(!Mesh)return false;
            TArray<FString> Lines;
            if(!FFileHelper::LoadFileToStringArray(Lines,*(FPaths::ProjectDir()/TEXT("Sockets")/(Take->GetName()+TEXT(".csv"))))||Lines.Num()!=Count)return false;
            Sockets.Reset();
            for(auto& Line:Lines){
                TArray<FString> Fields;Line.ParseIntoArray(Fields,TEXT(","),false);
                if(Fields.Num()!=7)return false;
                auto Number=[&](int32 i){return FCString::Atod(*Fields[i]);};
                Sockets.Add(FTransform(FQuat(Number(3),Number(4),Number(5),Number(6)).GetNormalized(),FVector(Number(0),Number(1),Number(2))));
            }
            Prop=NewObject<UStaticMeshComponent>(Rig->GetOwner());
            Rig->GetOwner()->AddInstanceComponent(Prop);Prop->SetMobility(EComponentMobility::Movable);
            Prop->SetStaticMesh(Mesh);Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Prop->RegisterComponent();
        }
    }
    Eyes->GetCameraComponent()->SetMobility(EComponentMobility::Movable);
    const FVector Eye=Hands?(Original?FVector(6,-2,166):FVector(0,-12,160)):FVector(0,FCString::Atod(*V[8]),FCString::Atod(*V[9]));
    const FRotator Rot=Hands&&Original?FRotator(-30,-78,0):FRotator(0,-90,0);
    Eyes->SetActorLocationAndRotation(Eye,Rot);
    Eyes->GetCameraComponent()->SetFieldOfView(Hands?110.f:52.f);
    FString Header=TEXT("frame,eyeX,eyeY,eyeZ,pitch,yaw,roll,hfov");
    for(int32 i=0;i<Rig->GetNumBones();++i)Header+=TEXT(",")+Rig->GetBoneName(i).ToString();
    Header+=TEXT("\n");
    if(!FFileHelper::SaveStringToFile(Header,*(Destination/TEXT("poses.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return false;
    Seek(0);
    return true;
}

void AFlowReviewMode::UpdateProp(){
    if(Prop){
        FTransform T=Sockets[FMath::Max(0,Frame)]*Rig->GetComponentTransform();
        T.SetRotation(T.GetRotation()*FRotator(0,-90,0).Quaternion());
        Prop->SetWorldTransform(T);
    }
}
void AFlowReviewMode::WritePose(){
    FVector Eye;FRotator Rot;
    GetWorld()->GetFirstPlayerController()->GetPlayerViewPoint(Eye,Rot);
    FString Row=FString::Printf(TEXT("%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f"),Frame,Eye.X,Eye.Y,Eye.Z,Rot.Pitch,Rot.Yaw,Rot.Roll,Eyes->GetCameraComponent()->FieldOfView);
    for(int32 i=0;i<Rig->GetNumBones();++i){
        const FTransform T=Rig->GetBoneTransform(i);
        const FVector X=T.GetLocation();const FQuat Q=T.GetRotation();
        Row+=FString::Printf(TEXT(",%.6f,%.6f,%.6f,%.8f,%.8f,%.8f,%.8f"),X.X,X.Y,X.Z,Q.X,Q.Y,Q.Z,Q.W);
    }
    Row+=TEXT("\n");
    if(!FFileHelper::SaveStringToFile(Row,*(Destination/TEXT("poses.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append))FPlatformMisc::RequestExit(false);
}

