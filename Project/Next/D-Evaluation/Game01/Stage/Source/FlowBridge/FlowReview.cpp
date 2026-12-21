#include "FlowBridge.h"
#include "Animation/AnimSequence.h"
#include "Animation/SkeletalMeshActor.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "UnrealClient.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"

AFlowReviewMode::AFlowReviewMode() {
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PrePhysics;
    DefaultPawnClass=nullptr;
}
void AFlowReviewMode::StartPlay() {
    Super::StartPlay();
    Capture=FParse::Value(FCommandLine::Get(),TEXT("FlowCapture="),Destination);
    for(TActorIterator<ACameraActor> It(GetWorld());It;++It) {
        if(It->ActorHasTag(TEXT("FlowEyes"))) {
            if(auto* PC=GetWorld()->GetFirstPlayerController()) {
                Eyes=*It; PC->bAutoManageActiveCameraTarget=false;PC->SetViewTarget(*It);
            }
        }
    }
    for(TActorIterator<ASkeletalMeshActor> It(GetWorld());It;++It) {
        if(!It->ActorHasTag(TEXT("FlowActor"))) continue;
        Rig=It->GetSkeletalMeshComponent();
        Take=Cast<UAnimSequence>(Rig->AnimationData.AnimToPlay);
        break;
    }
    FString Deck;
    if(FParse::Value(FCommandLine::Get(),TEXT("Deck="),Deck)){
        Capture=true;
        if(!FFileHelper::LoadFileToStringArray(Tests,*Deck)||!NextTest()){UE_LOG(LogTemp,Error,TEXT("G01 list failed"));FPlatformMisc::RequestExit(false);return;}
        UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&AFlowReviewMode::OnFrame);
        return;
    }
    if(!Rig||!Take) {
        if(Capture){UE_LOG(LogTemp,Error,TEXT("No FlowLab take found")); FPlatformMisc::RequestExit(false);}
        return;
    }
    Hands=Take->GetName().StartsWith(TEXT("A_Hands_"));
    Rate=Take->GetSamplingFrameRate().AsDecimal(); Count=Take->GetNumberOfSampledKeys();
    UE_LOG(LogTemp,Display,TEXT("FLOWPLAY %s keys=%d fps=%.8f"),*Take->GetPathName(),Count,Rate);
    Rig->SetDisablePostProcessBlueprint(true);
    Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Rig->SetForcedLOD(1);Rig->SetBoundsScale(8.f);
    Rig->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Rig->SetAnimation(Take);Rig->SetPlayRate(0.f);
    Rig->AddTickPrerequisiteActor(this);
    if (Hands) {
        for(FName N:{FName(TEXT("neck_01")),FName(TEXT("thigh_l")),FName(TEXT("thigh_r"))})
            Rig->HideBoneByName(N,EPhysBodyOp::PBO_None);
        Rig->SetCastShadow(false);
    }
    if(Capture) {
        IFileManager::Get().MakeDirectory(*Destination,true);
        UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&AFlowReviewMode::OnFrame);
    }
    Seek(0);
}
void AFlowReviewMode::Seek(int32 Index) {
    double At=Index/Rate;
    if((Tests.IsEmpty()&&Hands)||MaskHands)for(int32 H=0;H<2;++H) {
        FName Name(H?TEXT("upperarm_r"):TEXT("upperarm_l"));
        bool Visible=Take->EvaluateCurveData(FName(H?TEXT("FlowHand_R"):TEXT("FlowHand_L")),FAnimExtractContext(At+.001/Rate))>.5f;
        if(Visible && Rig->IsBoneHiddenByName(Name))Rig->UnHideBoneByName(Name);
        if(!Visible && !Rig->IsBoneHiddenByName(Name))Rig->HideBoneByName(Name,EPhysBodyOp::PBO_None);
    }
    Rig->SetPosition(float(At),false);Rig->TickAnimation(0.f,false);
    Rig->RefreshBoneTransforms();Rig->MarkRenderDynamicDataDirty();UpdateProp();
}
void AFlowReviewMode::Tick(float Dt) {
    Super::Tick(Dt);
    if(!Take||Count<2)return;
    if(Capture) {
        if(Frame<0||Frame==Recorded)++Frame;
        if(Frame>=Count){if(!Tests.IsEmpty()&&NextTest())return; FPlatformMisc::RequestExit(false);return;}
        if(Frame>=0){Seek(Frame);FScreenshotRequest::RequestScreenshot(false);}
        return;
    }
    if(auto* PC=GetWorld()->GetFirstPlayerController()) {
        if(PC->WasInputKeyJustPressed(EKeys::SpaceBar))Running=!Running;
        int32 Step=int32(PC->WasInputKeyJustPressed(EKeys::Right))-int32(PC->WasInputKeyJustPressed(EKeys::Left));
        if(Step){Running=false;Clock=FMath::Clamp(FMath::FloorToDouble(Clock*Rate+.001)+Step,0.,double(Count-1))/Rate;}
        if(PC->WasInputKeyJustPressed(EKeys::Home)) Clock=0.;
    }
    if(Running) Clock=FMath::Fmod(Clock+Dt,Count/Rate);
    const int32 Next=FMath::Clamp(FMath::FloorToInt(Clock*Rate+.00001),0,Count-1);
    if(Frame!=Next){Frame=Next;Seek(Next);}
}
void AFlowReviewMode::OnFrame(int32 Width,int32 Height,const TArray<FColor>& Pixels) {
    if(!Capture||Frame<0||Frame>=Count||Recorded==Frame)return;
    int32 Lit=0;
    for(int32 I=0;I<Pixels.Num();I+=1379) if(Pixels[I].B>18||Pixels[I].R>18||Pixels[I].G>18)++Lit;
    if(Lit<8){if(++Dark>80)FPlatformMisc::RequestExit(false);return;}
    TArray64<uint8> Jpg;
    if(!FImageUtils::CompressImage(Jpg,TEXT("jpg"),FImageView(Pixels.GetData(),Width,Height),96))return;
    const FString File=Destination/FString::Printf(TEXT("%06d.jpg"),Frame);
    if(!FFileHelper::SaveArrayToFile(Jpg,*File)){FPlatformMisc::RequestExit(false);return;}
    if(!Tests.IsEmpty()){WritePose(); Recorded=Frame;return;}
    FString Row=FString::FromInt(Frame);
    for(const TCHAR* Key : {TEXT("pelvis"),TEXT("hand_l"),TEXT("hand_r"),TEXT("index_03_l"),TEXT("index_03_r"),TEXT("foot_l"),TEXT("foot_r")}) {
        const FTransform P=Rig->GetSocketTransform(FName(Key),RTS_Component);
        const FVector X=P.GetLocation();const FQuat R=P.GetRotation();
        Row+=FString::Printf(TEXT(",%.6f,%.6f,%.6f,%.7f,%.7f,%.7f,%.7f"),X.X,X.Y,X.Z,R.X,R.Y,R.Z,R.W);
    }
    Row+=TEXT("\n");
    FFileHelper::SaveStringToFile(Row,*(Destination/TEXT("runtime.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
    Recorded=Frame;
}

