#include "InteractionMode.h"
#include "Components/PoseableMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "ProceduralMeshComponent.h"
#include "SceneView.h"
#include "UnrealClient.h"

namespace Interaction {
const TCHAR* Owner(uint8 Mask);
const TCHAR* Status(EInteractionStep Step);
constexpr auto Encoding=FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM;
FString Transform(const FTransform& T) {
    auto p=T.GetTranslation(); auto q=T.GetRotation();
    return FString::Printf(TEXT(",%.9f,%.9f,%.9f,%.10f,%.10f,%.10f,%.10f"),p.X,p.Y,p.Z,q.X,q.Y,q.Z,q.W);
}
}

bool AInteractionMode::BeginRecord() {
    if (!IFileManager::Get().DirectoryExists(*Proof)) return false;
    for (const TCHAR* filename:{TEXT("runtime.csv"),TEXT("UE-pose.bin"),TEXT("frames.csv"),TEXT("000000.jpg")})
        if (IFileManager::Get().FileExists(*(Proof/filename))) return false;
    FString names;
    for (auto bone:Take.Names) names+=bone.ToString()+TEXT("\n");
    if (!FFileHelper::SaveStringToFile(names,*(Proof/TEXT("bones.txt")),Interaction::Encoding)) return false;
    RuntimeRows=TEXT("frame,clock_s,source_frame,source_s,mode,paused,key,gate,owner,visible,L,R,risk,x,y,z,qx,qy,qz,qw,support_source,support_clearance_cm\n");
    CameraRows=TEXT("frame,width,height,lit,eye_x,eye_y,eye_z,qx,qy,qz,qw,hfov,fx,fy,cx,cy,camera_error_cm,rotation_error_deg");
    for (int i=0;i<4;i++) for (int j=0;j<4;j++) CameraRows+=FString::Printf(TEXT(",m%d%d"),i,j);
    CameraRows+=TEXT("\n");
    UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&AInteractionMode::Screenshot);
    return true;
}

void AInteractionMode::Readback() {
    const auto& s=Take.Samples[Frame];
    int l=int(Rig->IsVisible() && !Rig->IsBoneHiddenByName(TEXT("forearm_L")));
    int r=int(Rig->IsVisible() && !Rig->IsBoneHiddenByName(TEXT("forearm_R")));
    RuntimeRows+=FString::Printf(TEXT("%d,%.10f,%d,%.10f,%s,%d,%s,%d,%s,%d,%d,%d,%.8f"),
        Shot,Shot/Take.Fps,Frame,Frame/Take.Fps,Interaction::Status(State),int(Paused),*Event,int(s.Gate),
        Interaction::Owner(s.Owner),int(Prop->IsVisible()),l,r,double(s.Risk));
    const auto transform=Prop->GetComponentTransform();
    RuntimeRows+=Interaction::Transform(transform)+TEXT(",")+Take.SupportSource+TEXT(",");
    if (!Take.SupportSource.IsEmpty() && Prop->IsVisible())
        RuntimeRows+=FString::Printf(TEXT("%.9f"),Take.Clearance(transform));
    RuntimeRows+=TEXT("\n");
    BonesOut.Append(reinterpret_cast<const uint8*>(&Shot),4);
    for (int index:Take.Bones) {
        auto t=Rig->GetBoneTransform(index);
        auto p=t.GetLocation(); auto q=t.GetRotation();
        const float row[]={float(p.X),float(p.Y),float(p.Z),float(q.X),float(q.Y),float(q.Z),float(q.W)};
        BonesOut.Append(reinterpret_cast<const uint8*>(row),sizeof(row));
    }
}

void AInteractionMode::Screenshot(int32 W,int32 H,const TArray<FColor>& Pixels) {
    if (!Capturing || Finished || Shot<0 || Shot==Written) return;
    int lit=0;
    for (int y=H/5;y<4*H/5;y+=15) for (int x=W/5;x<4*W/5;x+=15) {
        auto c=Pixels[y*W+x];
        if (c.R>16 || c.G>16 || c.B>16) ++lit;
    }
    if (lit<6) return;
    auto* pc=GetWorld()->GetFirstPlayerController();
    auto* local=pc->GetLocalPlayer();
    FSceneViewProjectionData data;
    if (!local || !local->GetProjectionData(GetWorld()->GetGameViewport()->Viewport,data)) {
        Stop(TEXT("No projection readback")); return;
    }
    const auto rect=data.GetConstrainedViewRect();
    if (rect.Width()!=W || rect.Height()!=H) { Stop(TEXT("Viewport clipped")); return; }
    const auto& camera=pc->PlayerCameraManager->GetCameraCacheView();
    auto orientation=camera.Rotation.Quaternion();
    const auto& mat=data.ProjectionMatrix;
    CameraRows+=FString::Printf(TEXT("%d,%d,%d,%d"),Shot,W,H,lit);
    CameraRows+=Interaction::Transform(FTransform(orientation,data.ViewOrigin));
    CameraRows+=FString::Printf(TEXT(",%.9f,%.9f,%.9f,%.9f,%.9f,%.9f,%.9f"),
        FMath::RadiansToDegrees(2.*FMath::Atan(1./mat.M[0][0])),
        W*.5*mat.M[0][0],H*.5*mat.M[1][1],W*.5*(1.+mat.M[2][0]),H*.5*(1.-mat.M[2][1]),
        (data.ViewOrigin-Camera->GetComponentLocation()).Size(),
        FMath::RadiansToDegrees(Camera->GetComponentQuat().AngularDistance(orientation)));
    auto vp=data.ComputeViewProjectionMatrix();
    for (int i=0;i<4;i++) for (int j=0;j<4;j++)
        CameraRows+=FString::Printf(TEXT(",%.12f"),vp.M[i][j]);
    CameraRows+=TEXT("\n");
    TArray64<uint8> jpg;
    FString path=Proof/FString::Printf(TEXT("%06d.jpg"),Shot);
    if (!FImageUtils::CompressImage(jpg,TEXT("jpg"),FImageView(Pixels.GetData(),W,H),96) ||
        !FFileHelper::SaveArrayToFile(jpg,*path)) { Stop(TEXT("Could not save frame")); return; }
    Written=Shot;
}

void AInteractionMode::Flush() {
    if (!FFileHelper::SaveStringToFile(RuntimeRows,*(Proof/TEXT("runtime.csv")),Interaction::Encoding) ||
        !FFileHelper::SaveStringToFile(CameraRows,*(Proof/TEXT("frames.csv")),Interaction::Encoding) ||
        !FFileHelper::SaveArrayToFile(BonesOut,*(Proof/TEXT("UE-pose.bin")))) {
        Stop(TEXT("Failed to write UE readback")); return;
    }
    UE_LOG(LogTemp,Display,TEXT("INTERACTION DONE frames=%d partial=%d"),Shot,int(Take.Partial));
    Finished=true;
    FPlatformMisc::RequestExit(false);
}
