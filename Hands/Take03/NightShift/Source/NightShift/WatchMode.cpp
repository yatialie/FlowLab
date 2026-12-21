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
 IsNote=GetWorld()->GetMapName().Contains(TEXT("Note"));
 IsKey=GetWorld()->GetMapName().Contains(TEXT("Key"));
 Auto=FParse::Param(FCommandLine::Get(),TEXT("Showcase"));
 Rehearse=FParse::Param(FCommandLine::Get(),TEXT("CueTest"));
 Stops=IsKey?TArray<double>{1.94,3.96,5.54,7.36,9.98}:TArray<double>{2.28,4.10,7.19,8.75,11.98};
 TArray<FString> Lines;
 if(IsNote)Stops={2.74,5.14,7.92,11.98,14.98};
 const FString File=FPaths::ProjectContentDir()/TEXT("Timing")/(IsNote?TEXT("Note.csv"):IsKey?TEXT("Key.csv"):TEXT("Lamp.csv"));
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
 if(!Lens||!Rig||Samples.Num()<600){UE_LOG(LogTemp,Error,TEXT("Missing camera or animation data"));return;}
 UE_LOG(LogTemp,Display,TEXT("WATCH: ready samples=%d tags=%d interactive=%d"),Samples.Num(),Props.Num(),!Auto);
 Capture=FParse::Param(FCommandLine::Get(),TEXT("ReviewFrames"));
 if(Capture){
  SessionFolder=FPaths::ProjectSavedDir()/TEXT("Proof")/(IsNote?TEXT("Note"):IsKey?TEXT("Key"):TEXT("Torch"));
  IFileManager::Get().MakeDirectory(*SessionFolder,true);
  UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&AWatchMode::OnFrame);
 }
 Clock=0.;Goal=Stops.Last();Running=Auto;Show(0.);
 if(Auto)StartAudio();
}
void AWatchMode::OnFrame(int32 W,int32 H,const TArray<FColor>& Pixels){
 if(!Capture||CaptureFrame<0||CaptureFrame>=Samples.Num()-1)return;
 TArray64<uint8> Bytes;
 const FImageView View(Pixels.GetData(),W,H);
 if(!FImageUtils::CompressImage(Bytes,TEXT("jpg"),View,99))return;
 const FString File=SessionFolder/FString::Printf(TEXT("%05d.jpg"),CaptureFrame);
 FFileHelper::SaveArrayToFile(Bytes,*File);
 if(CaptureFrame%60==0||CaptureFrame==Samples.Num()-2)UE_LOG(LogTemp,Display,TEXT("PROOF %d %d x %d at %.4f"),CaptureFrame,W,H,Clock);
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
 if(!Rig||!Lens||Samples.Num()<600)return;
 auto* PC=GetWorld()->GetFirstPlayerController();
 if(!PC)return;
 if(Capture){++CaptureFrame;if(CaptureFrame>=0&&CaptureFrame<Samples.Num()-1)FScreenshotRequest::RequestScreenshot(false);if(Auto){Clock=FMath::Max(0,CaptureFrame)/60.;Show(Clock);return;}}
 auto Press=[PC](const FKey& K){return PC->WasInputKeyJustPressed(K);};
 if(Press(EKeys::R)){InspectOffset=FVector::ZeroVector;LookX=LookY=0.;Clock=0.;Running=false;YawOffset=PitchOffset=0.;Goal=Stops.Last();StartAudio();}
 if(Press(EKeys::E)||Press(EKeys::LeftMouseButton)|| (Rehearse&&!Running)) Next();
 if(Press(EKeys::Enter)){if(Clock>=Stops.Last()-.001)Clock=0.;Running=true;Goal=Stops.Last();StartAudio();}
 if(Press(EKeys::SpaceBar)){
  if(Clock>=Stops.Last()-.001){Clock=0.;Goal=Stops.Last();}
  if(!Running&&Goal<=Clock+.001)Goal=Stops.Last();
  Running=!Running;StartAudio();
 }
 if(Press(EKeys::F)){Speed=Speed==1.?.35:1.;StartAudio();}
 if(!Running&&(Press(EKeys::Left)||Press(EKeys::Right))){
  Clock=FMath::Clamp(Clock+(Press(EKeys::Left)?-1.:1.)/60.,0.,Stops.Last());
 }
 const FKey Jump[5]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five};
 for(int j=0;j<5;j++)if(Press(Jump[j])){Running=false;Goal=Clock=Stops[j];YawOffset=PitchOffset=0.;StartAudio();}
 if(!Auto){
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
 if(!IsKey&&!IsNote&&!Auto&&!PC->IsInputKeyDown(EKeys::RightMouseButton)&&!PC->IsInputKeyDown(EKeys::LeftShift)&&Clock>3.52&&Clock<6.68){
  float Dx,Dy;PC->GetInputMouseDelta(Dx,Dy);
  if(Rehearse){Dx=.5f;Dy=.35f;}
  YawOffset=FMath::Clamp(YawOffset+.085*Dx,-18.,18.);
  PitchOffset=FMath::Clamp(PitchOffset+.075*Dy,-11.,11.);
 }else{YawOffset=PitchOffset=0.;}
 if(Running){
  Clock=FMath::Min(Goal,Clock+Dt*Speed);
  if(Clock>=Goal-1.e-6){Running=false;if(Sound)Sound->Stop();
   UE_LOG(LogTemp,Display,TEXT("WATCH: stopped %.3f"),Clock);
   if(Rehearse&&Goal==Stops.Last())Rehearse=false;
  }
 }
 Show(Clock);
}
void AWatchMode::Show(double Time){
 double F=FMath::Clamp(Time*60.,0.,Samples.Num()-1.00001);
 int32 i=FMath::FloorToInt(F);
 auto val=[&](int k)->double{return FMath::Lerp(Samples[i][k],Samples[i+1][k],float(F-i));};
 auto pos=[&](int k){return FVector(val(k),-val(k+1),val(k+2));};
 const FVector Eye=pos(0);
 double w=FMath::SmoothStep(3.52,4.00,Time)*(1.-FMath::SmoothStep(6.09,6.68,Time));
 const FRotator Fine(PitchOffset*w,YawOffset*w,0.);
 FRotator View=(pos(3)-Eye).Rotation();View.Roll=val(7);
 View.Pitch+=Fine.Pitch*.38;View.Yaw+=Fine.Yaw*.42;
 View.Yaw+=LookX;View.Pitch=FMath::Clamp(View.Pitch+LookY,-88.,85.);Lens->GetOwner()->SetActorLocationAndRotation(Eye+InspectOffset,View);
 Lens->SetFieldOfView(val(6));
 Rig->SetPosition(Time,false);
 if(IsNote)return;
 auto Actor=[this](const TCHAR* Name)->AActor*{return Props.FindRef(FString(Name));};
 if(IsKey){
  if(auto* LED=Actor(TEXT("Unlocked"))) LED->SetActorHiddenInGame(Time<5.45);
  if(auto* Red=Actor(TEXT("Red"))) Red->SetActorHiddenInGame(Time>=5.45);
  if(auto* Light=Actor(TEXT("Jamb"))){ if(auto* Bulb=Light->FindComponentByClass<ULightComponent>())Bulb->SetLightColor(Time>=5.45?FLinearColor(.08f,1.f,.41f):FLinearColor(1.f,.06f,.01f)); }
  if(auto* Door=Actor(TEXT("Leaf"))){Door->SetActorRotation(FRotator(0.,val(8),0.));}
  return;
 }
 const FVector Pivot=pos(8),Dir=Fine.RotateVector(pos(14)).GetSafeNormal();
 Rig->GetOwner()->SetActorLocationAndRotation(Pivot-Fine.RotateVector(Pivot),Fine);
 bool Light=Time>=2.95;
 auto Illuminate=[&](const TCHAR* Name,double Distance){
  if(auto* Prop=Actor(Name)){
   Prop->SetActorLocationAndRotation(Pivot+Distance*Dir,Dir.Rotation());
   if(ULightComponent* L=Prop->FindComponentByClass<ULightComponent>())L->SetVisibility(Light);
  }
 };
 Illuminate(TEXT("SpotA"),13.72);Illuminate(TEXT("SpotB"),13.81);Illuminate(TEXT("Bloom"),14.3);
 if(auto* P=Actor(TEXT("Lens"))){
  FRotator R=Dir.Rotation();R.Pitch-=90.;
  P->SetActorLocationAndRotation(Pivot+13.11*Dir,R);
  P->SetActorScale3D(FVector(.0565,.0565,.0029));P->SetActorHiddenInGame(!Light);
 }
 if(auto* P=Actor(TEXT("Power"))){P->SetActorLocation(Pivot+Fine.RotateVector(pos(17)-Pivot));P->SetActorScale3D(FVector(.0033));P->SetActorHiddenInGame(!Light);}
}
