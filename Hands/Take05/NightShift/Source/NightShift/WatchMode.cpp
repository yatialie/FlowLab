#include "WatchMode.h"
#include "Engine/GameViewportClient.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "UnrealClient.h"
#include "Modules/ModuleManager.h"
#include "EngineUtils.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/LightComponent.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "GameFramework/PlayerController.h"
#include "Sound/AmbientSound.h"
#include "Animation/SkeletalMeshActor.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"
#include "Misc/FileHelper.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, NightShift, "NightShift");

AWatchMode::AWatchMode(){
 PrimaryActorTick.bCanEverTick=true;
 PrimaryActorTick.TickGroup=TG_PrePhysics;
 DefaultPawnClass=nullptr;
 HUDClass=nullptr;
}

void AWatchMode::StartPlay(){
 Super::StartPlay();
 Loop=FParse::Param(FCommandLine::Get(),TEXT("LoopReel"));
 if(FParse::Param(FCommandLine::Get(),TEXT("Side")))EyeMode=1;
 if(FParse::Param(FCommandLine::Get(),TEXT("Overhead")))EyeMode=2;
 if(FParse::Param(FCommandLine::Get(),TEXT("Reverse")))EyeMode=3;
 FParse::Value(FCommandLine::Get(),TEXT("ReviewStart="),StartAt);
 FParse::Value(FCommandLine::Get(),TEXT("ReviewEnd="),EndAt);
 FParse::Value(FCommandLine::Get(),TEXT("ReviewStride="),StepBy);
 StepBy=FMath::Clamp(StepBy,1,180);
 StartAt=FMath::Clamp(StartAt,0,179);
 EndAt=FMath::Clamp(EndAt,StartAt+1,180);
 Auto=FParse::Param(FCommandLine::Get(),TEXT("Showcase"));
 Rehearse=FParse::Param(FCommandLine::Get(),TEXT("CueTest"));
 Stops={1.43,2.40,3.43,4.50,6.0};
 TArray<FString> Lines;
 const FString File=FPaths::ProjectContentDir()/TEXT("Timing/Letter.csv");
 if(!FFileHelper::LoadFileToStringArray(Lines,*File)){ UE_LOG(LogTemp,Error,TEXT("No timing curve %s"),*File);return;}
 for(const FString& Line : Lines){
  TArray<FString> C;Line.ParseIntoArray(C,TEXT(","),true);
  TArray<float> V;for(const FString& N:C)V.Add(FCString::Atof(*N));if(V.Num()>=8)Samples.Add(MoveTemp(V));
 }
 APlayerController* PC=GetWorld()->GetFirstPlayerController();
 for(TActorIterator<AActor> It(GetWorld());It;++It){
  AActor* Obj=*It;
  if(auto* Seq=Cast<ALevelSequenceActor>(Obj)){if(Seq->GetSequencePlayer())Seq->GetSequencePlayer()->Stop();}
  if(auto* Mesh=Cast<ASkeletalMeshActor>(Obj)){
   Rig=Mesh->GetSkeletalMeshComponent();
   Rig->Stop();Rig->AddTickPrerequisiteActor(this);
  }
  if(auto* Cam=Cast<ACameraActor>(Obj);Cam&&Cam->ActorHasTag(TEXT("Eyes"))){
   Lens=Cam->GetCameraComponent(); if(PC){PC->bAutoManageActiveCameraTarget=false;PC->SetViewTarget(Cam);}
  }
  if(auto* Snd=Cast<AAmbientSound>(Obj)){Sound=Snd->GetAudioComponent();Sound->Stop();}
  for(FName Tag:Obj->Tags)Props.Add(Tag.ToString(),Obj);
 }
 if(!Lens||!Rig||Samples.Num()<181){UE_LOG(LogTemp,Error,TEXT("Missing camera or animation data"));return;}
 UE_LOG(LogTemp,Display,TEXT("WATCH: ready samples=%d tags=%d interactive=%d"),Samples.Num(),Props.Num(),!Auto);
 Capture=FParse::Param(FCommandLine::Get(),TEXT("ReviewFrames"));
 if(Capture){
  const FString Group=EyeMode==0?TEXT("Player"):EyeMode==1?TEXT("Side"):EyeMode==2?TEXT("Overhead"):TEXT("Reverse");
  SessionFolder=FPaths::ProjectSavedDir()/TEXT("Proof")/Group;
  CaptureFrame=StartAt-20;
  PoseLines.Add(TEXT("frame,bone,x,y,z,qx,qy,qz,qw,sx,sy,sz"));
  IFileManager::Get().MakeDirectory(*SessionFolder,true);
  UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&AWatchMode::OnFrame);
 }
 Clock=StartAt/30.;Goal=Stops.Last();Running=Auto;Show(Clock);
 if(Auto)StartAudio();
}
void AWatchMode::OnFrame(int32 W,int32 H,const TArray<FColor>& Pixels){
 if(!Capture||CaptureFrame<0||CaptureFrame>=Samples.Num()-1)return;
 TArray64<uint8> Bytes;
 const FImageView View(Pixels.GetData(),W,H);
 if(!FImageUtils::CompressImage(Bytes,TEXT("jpg"),View,99))return;
 const FString File=SessionFolder/FString::Printf(TEXT("%05d.jpg"),CaptureFrame);
 FFileHelper::SaveArrayToFile(Bytes,*File);
 SamplePose();
 if(CaptureFrame%30==0||CaptureFrame+StepBy>=EndAt)UE_LOG(LogTemp,Display,TEXT("PROOF %d %d x %d at %.4f"),CaptureFrame,W,H,Clock);
}
void AWatchMode::SamplePose(){
 if(!Rig)return;
 for(int32 Idx=0;Idx<Rig->GetNumBones();++Idx){
  const FString B=Rig->GetBoneName(Idx).ToString();
  const FTransform Tr=Rig->GetBoneTransform(Idx);
  const FVector P=Tr.GetLocation(), S=Tr.GetScale3D();
  const FQuat Q=Tr.GetRotation();
  PoseLines.Add(FString::Printf(TEXT("%d,%s,%.7f,%.7f,%.7f,%.8f,%.8f,%.8f,%.8f,%.6f,%.6f,%.6f"),CaptureFrame,*B,P.X,P.Y,P.Z,Q.X,Q.Y,Q.Z,Q.W,S.X,S.Y,S.Z));
 }
 if(CaptureFrame+StepBy>=EndAt) FFileHelper::SaveStringArrayToFile(PoseLines,*(SessionFolder/TEXT("Bones.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
void AWatchMode::StartAudio(){
 if(!Sound)return;
 Sound->Stop();
 if(Running && Speed==1.)Sound->Play(Clock);
}
void AWatchMode::Next(){
 if(Clock>=Stops.Last()-.001){ Clock=0.;YawOffset=PitchOffset=0.; }
 for(double Mark:Stops){
  if(Mark>Clock+.001){Goal=Mark;Running=true;StartAudio();UE_LOG(LogTemp,Display,TEXT("WATCH: cue %.2f -> %.2f"),Clock,Goal);break;}
 }
}
void AWatchMode::Tick(float Dt){
 Super::Tick(Dt);
 if(!Rig||!Lens||Samples.Num()<181)return;
 auto* PC=GetWorld()->GetFirstPlayerController();
 if(!PC)return;
 if(Capture){
  if(CaptureFrame<StartAt)++CaptureFrame;else CaptureFrame+=StepBy;
  if(CaptureFrame>=EndAt){FPlatformMisc::RequestExit(false);return;}
  if(CaptureFrame>=StartAt)FScreenshotRequest::RequestScreenshot(false);
  Clock=FMath::Max(StartAt,CaptureFrame)/30.; Show(Clock);return;
 }
 if(Auto&&Loop&&!Running&&Clock>=5.999){ Rest+=Dt; if(Rest>.65){Rest=0.;Clock=0.;Running=true;Goal=6.;StartAudio();} }
 if(PC->WasInputKeyJustPressed(EKeys::V))EyeMode=(EyeMode+1)%4;
 auto Press=[PC](const FKey& K){return PC->WasInputKeyJustPressed(K);};
 if(Press(EKeys::R)){InspectOffset=FVector::ZeroVector;LookX=LookY=0.;Clock=0.;Running=false;YawOffset=PitchOffset=0.;Goal=Stops.Last();StartAudio();}
 if(Press(EKeys::E)||Press(EKeys::LeftMouseButton)|| (Rehearse&&!Running)) Next();
 if(Press(EKeys::Enter)){if(Clock>=Stops.Last()-.001)Clock=0.;Running=true;Goal=Stops.Last();StartAudio();}
 if(Press(EKeys::SpaceBar)){
  if(Clock>=Stops.Last()-.001){Clock=0.;Goal=Stops.Last();}
  if(!Running&&Goal<=Clock+.001)Goal=Stops.Last();
  Running=!Running;StartAudio();
 }
 if(Press(EKeys::F)){Speed=Speed==1.?.25:1.;StartAudio();}
 if(!Running&&(Press(EKeys::Left)||Press(EKeys::Right))){
  Clock=FMath::Clamp(Clock+(Press(EKeys::Left)?-1.:1.)/30.,0.,Stops.Last());
 }
 const FKey Jump[5]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five};
 for(int j=0;j<5;j++)if(Press(Jump[j])){Running=false;Goal=Clock=Stops[j];YawOffset=PitchOffset=0.;StartAudio();}
 if(!Capture){
  auto Down=[PC](const FKey& K){return PC->IsInputKeyDown(K)?1.:0.;};
  float Dx,Dy;PC->GetInputMouseDelta(Dx,Dy);
  if(PC->IsInputKeyDown(EKeys::RightMouseButton)){
   LookX=FMath::Clamp(LookX+.12*Dx,-85.,85.);LookY=FMath::Clamp(LookY+.11*Dy,-48.,53.);
  }
  if(Press(EKeys::Home)){InspectOffset=FVector::ZeroVector;LookX=LookY=0.;}
  if(PC->IsInputKeyDown(EKeys::LeftShift)&&FMath::Abs(Dx)>.01){
   Running=false;Clock=FMath::Clamp(Clock+.0065*Dx,0.,Stops.Last());Goal=Stops.Last();if(Sound)Sound->Stop();
  }
  FVector Step=FRotator(0.,LookX,0.).RotateVector(FVector(Down(EKeys::D)-Down(EKeys::A),Down(EKeys::S)-Down(EKeys::W),Down(EKeys::PageUp)-Down(EKeys::PageDown)));
  InspectOffset+=Step.GetClampedToMaxSize(1.)*Dt*46.;
  InspectOffset.X=FMath::Clamp(InspectOffset.X,-50.,50.);
  InspectOffset.Y=FMath::Clamp(InspectOffset.Y,-19.,85.);
  InspectOffset.Z=FMath::Clamp(InspectOffset.Z,-14.,43.);
 }
 if(Running){
  Clock=FMath::Min(Goal,Clock+Dt*Speed);
  if(Clock>=Goal-1.e-6){Running=false;if(Sound)Sound->Stop();
   UE_LOG(LogTemp,Display,TEXT("WATCH: stopped %.3f"),Clock);
   if(Rehearse&&Goal==Stops.Last()){
     Rehearse=false;
     FPlatformMisc::RequestExit(false);
   }
  }
 }
 Show(Clock);
}
void AWatchMode::Show(double Time){
 double F=FMath::Clamp(Time*30.,0.,Samples.Num()-1.00001);
 int32 i=FMath::FloorToInt(F);
 auto val=[&](int k)->double{return FMath::Lerp(Samples[i][k],Samples[i+1][k],float(F-i));};
 auto pos=[&](int k){return FVector(val(k),-val(k+1),val(k+2));};
 FVector Eye=pos(0),Target=pos(3);
 double Fov=val(6),Tilt=val(7);
 const double Elevate=FMath::SmoothStep(1.89,3.68,Time);
 const double Extract=FMath::SmoothStep(3.9,5.86,Time);
 if(EyeMode==1){Eye=FVector(2.2,41.0,11.95);Target=FVector(.55,0.,3.32+5.9*Elevate+4.65*Extract);Fov=57.5+4.5*Extract;Tilt=0.;}
 else if(EyeMode==2){ Eye=FVector(0.,.38-3.*Extract,104.);Target=FVector(0.,-3.*Extract,0.0);Fov=34.8+6.4*Extract;Tilt=0.; }
 else if(EyeMode==3){Eye=FVector(6.,-35.5,33.9);Target=FVector(.1,.2,4.0+3.5*Elevate+4.75*Extract);Fov=67.;Tilt=0.;}
 FRotator View=(Target-Eye).Rotation();View.Roll=Tilt;
 View.Yaw+=LookX;View.Pitch=FMath::Clamp(View.Pitch+LookY,-89.5,85.);
 Lens->GetOwner()->SetActorLocationAndRotation(Eye+InspectOffset,View);
 Lens->SetFieldOfView(Fov);
 Rig->SetPosition(Time,false);
}
