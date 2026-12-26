#include "CupMode.h"
#include "Components/PoseableMeshComponent.h"
#include "ProceduralMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "UnrealClient.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"

namespace Cup {FString XYZ(FVector);FString XYZW(FQuat);}
void ACupMode::Record(){
    auto wrist=Rig->GetSocketTransform(bLeft?TEXT("wrist_L"):TEXT("wrist_R"));
    auto cup=Cups[Slot]->GetComponentTransform();
    auto rel=cup.GetRelativeTransform(wrist);
    FString row=FString::Printf(TEXT("%d,%.8f,%d,%d,%d,%d,%s,%.8f,%.7f,%d,%.8f"),Shot,Shot/(bReplay?Clip[Slot].Fps:30.),Slot,Phase,int(bPaused),View,*Event,Clock,Alpha,int(bAttached),AttachDelta);
    for(auto tr:{cup,wrist,rel})row+=TEXT(",")+Cup::XYZ(tr.GetLocation())+TEXT(",")+Cup::XYZW(tr.GetRotation());
    row+=TEXT(",")+Cup::XYZ(Lens->GetComponentLocation());
    if(SourceFrame>=0){
        auto& f=Motion[SourceFrame];row+=FString::Printf(TEXT(",%d,%d,%d\n"),f.Sensor,f.Valid,f.Depth);
    }else row+=TEXT(",-1,-1,-1\n");
    bool ok=FFileHelper::SaveStringToFile(row,*(ProofDir/TEXT("runtime.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
    if(!ok){UE_LOG(LogTemp,Error,TEXT("O1 unable to write pose log"));FPlatformMisc::RequestExit(false);return;}
    Proof.Append(reinterpret_cast<uint8*>(&Shot),4);
    for(int k:Clip[Slot].Bones){
        FTransform tr=Rig->GetBoneTransform(k);
        FVector p=tr.GetLocation();FQuat q=tr.GetRotation();
        float buf[]={float(p.X),float(p.Y),float(p.Z),float(q.X),float(q.Y),float(q.Z),float(q.W)};
        Proof.Append(reinterpret_cast<uint8*>(buf),28);
    }
}
void ACupMode::Screenshot(int32 w,int32 h,const TArray<FColor>& pixels){
    if(!bFilm||Shot<0||bDone||Shot==Written)return;
    int32 lit=0;
    for(int y=h/5;y<4*h/5;y+=15)for(int x=w/5;x<4*w/5;x+=15){
        auto c=pixels[y*w+x];
        if(c.G>25||c.B>25||c.R>25)lit++;
    }
    if(lit<6&&++Black<180)return;
    TArray64<uint8> jpg;
    FString name=ProofDir/FString::Printf(TEXT("%06d.jpg"),Shot);
    if(lit<6||!FImageUtils::CompressImage(jpg,TEXT("jpg"),FImageView(pixels.GetData(),w,h),96)||!FFileHelper::SaveArrayToFile(jpg,*name)){
        UE_LOG(LogTemp,Error,TEXT("O1 failed to save viewport %s"),*name);FPlatformMisc::RequestExit(false);return;
    }
    auto* pc=GetWorld()->GetFirstPlayerController();
    const auto& mc=pc->PlayerCameraManager->GetCameraCacheView();
    FString row=FString::Printf(TEXT("%d,%d,%d,%d,%d,%.6f,%.6f,%.6f\n"),Shot,View,w,h,lit,
      (mc.Location-Lens->GetComponentLocation()).Size(),FMath::RadiansToDegrees(Lens->GetComponentQuat().AngularDistance(mc.Rotation.Quaternion())),double(mc.FOV));
    FFileHelper::SaveStringToFile(row,*(ProofDir/TEXT("frames.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
    Written=Shot;
}
