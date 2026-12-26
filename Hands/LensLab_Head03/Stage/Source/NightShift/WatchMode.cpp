#include "WatchMode.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/StaticMeshActor.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Modules/ModuleManager.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/SkeletalMeshActor.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "EngineUtils.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "UnrealClient.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/MemoryReader.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, NightShift, "NightShift");

AWatchMode::AWatchMode(){
 PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickGroup=TG_PrePhysics;
 DefaultPawnClass=nullptr;HUDClass=AReviewHUD::StaticClass();
}

void AWatchMode::StartPlay(){
 Super::StartPlay();
 const TCHAR* Cmd=FCommandLine::Get();
 const FString Home=FPaths::ProjectContentDir()/TEXT("Takes");
 IFileManager::Get().FindFiles(Clips,*(Home/TEXT("*.ahp")),true,false);
 Clips.Sort();
 for(FString& C:Clips)C=FPaths::ConvertRelativePathToFull(Home/C);
 FString Initial;
 if(FParse::Value(Cmd,TEXT("Take="),Initial)){
   if(!Initial.EndsWith(TEXT(".ahp")))Initial+=TEXT(".ahp");
   if(FPaths::IsRelative(Initial))Initial=Home/Initial;
   Initial=FPaths::ConvertRelativePathToFull(Initial);
 }else if(Clips.Num())Initial=Clips[0];
 Overlay=FParse::Param(Cmd,TEXT("Info"));
 Loop=FParse::Param(Cmd,TEXT("LoopReel"));Running=!FParse::Param(Cmd,TEXT("Paused"));
 Capture=FParse::Param(Cmd,TEXT("ReviewFrames"));
 Verify=FParse::Param(Cmd,TEXT("AutoCheck"));
 CheckAll=FParse::Param(Cmd,TEXT("CheckAll"));
 FParse::Value(Cmd,TEXT("ViewModeId="),Mode);
 FParse::Value(Cmd,TEXT("ReviewStart="),StartAt);
 FParse::Value(Cmd,TEXT("ReviewEnd="),EndAt);
 FParse::Value(Cmd,TEXT("ReviewStride="),StepBy);
 auto* PC=GetWorld()->GetFirstPlayerController();
 for(TActorIterator<AActor> It(GetWorld());It;++It){
  if(auto* OldGrid=Cast<AStaticMeshActor>(*It)){OldGrid->SetActorHiddenInGame(true); OldGrid->SetActorEnableCollision(false);}
  if(auto* Cam=Cast<ACameraActor>(*It);Cam&&Cam->ActorHasTag(TEXT("Eyes"))){
   Lens=Cam->GetCameraComponent();if(PC){PC->bAutoManageActiveCameraTarget=false;PC->SetViewTarget(Cam);}
  }
  if(auto* Mesh=Cast<ASkeletalMeshActor>(*It);Mesh&&Mesh->ActorHasTag(TEXT("Performer"))){
   auto* Src=Mesh->GetSkeletalMeshComponent();Src->SetVisibility(false);Src->SetComponentTickEnabled(false);
   Rig=NewObject<UPoseableMeshComponent>(Mesh,TEXT("StreamPose"));
   Mesh->AddInstanceComponent(Rig);
   Rig->SetMobility(EComponentMobility::Movable);Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);
   Rig->SetSkinnedAssetAndUpdate(Src->GetSkeletalMeshAsset(),true);
   Rig->SetBoundsScale(18.0f);Rig->SetCastShadow(true);Rig->bCastDynamicShadow=true;
   Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
   Rig->RegisterComponent();Rig->AddTickPrerequisiteActor(this);
   Rig->SetWorldTransform(FTransform::Identity);
  }
 }
 FString Track;
 bool HasTrack=FParse::Value(Cmd,TEXT("LensTrack="),Track);
 LabNative=HasTrack&&FParse::Param(Cmd,TEXT("NativeArms"));
 bool Loaded=Rig&&Lens&&(LabNative?LoadFixture(Track,true):Load(Initial));
 if(Loaded&&HasTrack&&!LabNative)Loaded=LoadFixture(Track,false);
 double HAngle=0;
 if(FParse::Value(Cmd,TEXT("HFOV="),HAngle)&&HAngle>=20&&HAngle<=150)Fov=HAngle;
 if(!Loaded){
  UE_LOG(LogTemp,Error,TEXT("HANDS: cannot load stage or take %s"),*Initial);
  if(Capture||Verify)FPlatformMisc::RequestExit(false);
  return;
 }
 if(Capture){
  FString Group;
  if(!FParse::Value(Cmd,TEXT("ReviewGroup="),Group))Group=FPaths::GetBaseFilename(Initial);
  Group=FPaths::MakeValidFileName(Group);
  FString ReviewRoot;
  if(!FParse::Value(Cmd,TEXT("ReviewRoot="),ReviewRoot)||ReviewRoot.IsEmpty())
    ReviewRoot=FPaths::ProjectSavedDir()/TEXT("Proof");
  SessionFolder=ReviewRoot/Group;
  IFileManager::Get().MakeDirectory(*SessionFolder,true);
  UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&AWatchMode::OnFrame);
  StepBy=FMath::Clamp(StepBy,1,Frames);
  StartAt=FMath::Clamp(StartAt,0,Frames-1);
  EndAt=EndAt<=0?Frames:FMath::Clamp(EndAt,StartAt+1,Frames);
  Pos=StartAt-45;Clock=StartAt/Fps;
 }
 FString Setup;
 if(FParse::Value(Cmd,TEXT("PlainScene="),Setup))InitRoom(Setup);
 if(FParse::Param(Cmd,TEXT("FourThree"))){
  Aspect=4./3.; Lens->SetAspectRatio(Aspect);
 }
 if(Capture&&FParse::Param(Cmd,TEXT("SaveDepth"))){
  DepthTarget=NewObject<UTextureRenderTarget2D>(this);
  DepthTarget->ClearColor=FLinearColor::Black;
  DepthTarget->RenderTargetFormat=RTF_RGBA32f;
  DepthTarget->InitAutoFormat(512,384);
  DepthTarget->UpdateResourceImmediate(true);
  DepthSensor=NewObject<USceneCaptureComponent2D>(Lens->GetOwner());
  Lens->GetOwner()->AddInstanceComponent(DepthSensor);
  DepthSensor->SetMobility(EComponentMobility::Movable);
  DepthSensor->TextureTarget=DepthTarget;
  DepthSensor->CaptureSource=ESceneCaptureSource::SCS_SceneDepth;
  DepthSensor->bCaptureEveryFrame=true;
  DepthSensor->bCaptureOnMovement=false;
  DepthSensor->ShowFlags.SetTemporalAA(false);
  DepthSensor->ShowFlags.SetAntiAliasing(false);
  DepthSensor->RegisterComponent();
 }
 Hint=Capture||Verify?0.:3.;Show(Clock);
}
bool AWatchMode::Load(const FString& Path){
 TArray<uint8> Bytes;
 if(!Rig||!FFileHelper::LoadFileToArray(Bytes,*Path)||Bytes.Num()<32)return false;
 FMemoryReader In(Bytes);
 uint32 Id=0,Ver=0;int32 Size=0,Bones=0;float Fr=0,Hf=0,Ar=0,Zero=0;
 In<<Id<<Ver<<Size<<Bones<<Fr<<Hf<<Ar<<Zero;
 if(Id!=0x31504841||Ver!=1||Size<1||Bones!=66||!FMath::IsFinite(Fr+Hf+Ar)||Fr<=0||Fr>480||Hf<5||Hf>170||Ar<.18||Ar>6||32LL*(Bones+1)+int64(Size)*(28*Bones+4)!=Bytes.Num())return false;
 TArray<int32> Ids;TArray<FString> Labels;TArray<int32> Sides;
 for(int j=0;j<Bones;++j){
  ANSICHAR Nm[33]={0};In.Serialize(Nm,32);FString Name=ANSI_TO_TCHAR(Nm);
  int32 Idx=Rig->GetBoneIndex(FName(*Name));
  if(Idx<0||Ids.Contains(Idx)){UE_LOG(LogTemp,Error,TEXT("HANDS missing bone %s"),*Name);return false;}
  Ids.Add(Idx);Labels.Add(Name);Sides.Add(Name.EndsWith(TEXT("_R"))?0:1);
 }
 TArray<FTransform> NewData;TArray<float> Scores;NewData.Reserve(Size*Bones);Scores.Reserve(Size);
 for(int i=0;i<Size;++i){
  float Tag=0;In<<Tag;if(!FMath::IsFinite(Tag))return false;Scores.Add(Tag);
  for(int j=0;j<Bones;++j){
   float A[7];In.Serialize(A,28);
   for(float V:A)if(!FMath::IsFinite(V))return false;
   FQuat Q(A[3],A[4],A[5],A[6]);if(FMath::Abs(Q.SizeSquared()-1.)>.004)return false;
   NewData.Emplace(Q.GetNormalized(),FVector(A[0],A[1],A[2]));
  }
 }
 if(In.IsError())return false;
 Risk=MoveTemp(Scores);Data=MoveTemp(NewData);BoneMap=MoveTemp(Ids);Names=MoveTemp(Labels);HandSide=MoveTemp(Sides);
 Fps=Fr;Fov=Hf;Aspect=Ar;Frames=Size;N=Bones;Clock=0;Duration=Frames/Fps;Prev=-1;ClipPath=Path;
 Current=Clips.IndexOfByKey(Path);Yaw=Pitch=0.;Zoom=1.;
 Marks.Reset();
 for(int i=0;i<Frames;++i){
  if(Risk[i]<.5f)continue;
  if(Marks.IsEmpty()||i-Marks.Last()>Fps*.5)Marks.Add(i);
  else if(Risk[i]>Risk[Marks.Last()])Marks.Last()=i;
 }
 Lens->bConstrainAspectRatio=true;Lens->SetAspectRatio(Ar);
 UE_LOG(LogTemp,Display,TEXT("HANDS: loaded %s / %d frames / %.5f fps / %.3f deg / %d bones / %d marks"),*Path,Frames,Fps,Fov,N,Marks.Num());
 return true;
}
bool AWatchMode::LoadFixture(const FString& Path,bool Body){
 TArray<uint8> Buf;
 if(!FFileHelper::LoadFileToArray(Buf,*Path))return false;
 FMemoryReader S(Buf);int32 Ver=0,Count=0,Size=0,Rifle=0;float Hz=60.f;
 S<<Ver<<Count<<Size<<Rifle<<Hz;
 if(Ver!=1024||Count<1||Size<1||Size>600||Buf.Num()!=20+Size*32+Count*(Size+1)*28)return false;
 if(Body){
  USkeletalMesh* Src=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
  if(!Src)return false;
  Rig->SetSkinnedAssetAndUpdate(Src,true);Rig->SetForcedLOD(1);Rig->SetBoundsScale(25);
  Rig->SetCastShadow(false);
  Rig->EmptyOverrideMaterials();
  if(FParse::Param(FCommandLine::Get(),TEXT("Matte"))){
   auto* Mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Watch/M_Skin04.M_Skin04"));
   if(Mat)for(int32 mat=0;mat<Rig->GetNumMaterials();mat++)Rig->SetMaterial(mat,Mat);
  }
  Frames=Count;Fps=Hz;Fov=90;Aspect=16./9.;Duration=Frames/Fps;Risk.Init(0.f,Frames);
  ClipPath=Path;Names.Empty();BoneMap.Empty();Data.Empty();N=Size;
  Lens->bConstrainAspectRatio=true;Lens->SetAspectRatio(Aspect);
 }else if(Count!=Frames||!FMath::IsNearlyEqual(double(Hz),double(Fps)))return false;
 for(int32 j=0;j<Size;++j){
  ANSICHAR name[33]={0};S.Serialize(name,32);if(!Body)continue;
  FString nm=ANSI_TO_TCHAR(name);int32 b=Rig->GetBoneIndex(FName(*nm));
  if(b==INDEX_NONE){UE_LOG(LogTemp,Error,TEXT("Unknown bone %s"),*nm);return false;}
  Names.Add(nm);BoneMap.Add(b);
 }
 if(Body){
  for(const FString& nm:Names){FName pn=Rig->GetParentBone(FName(*nm));LabParents.Add(Names.IndexOfByKey(pn.ToString()));}
 }
 auto loadTransform=[&S](){
  float v[7];S.Serialize(v,28);
  FQuat q(v[3],v[4],v[5],v[6]);q.Normalize();
  return FTransform(q,FVector(v[0],v[1],v[2]));
 };
 TArray<FTransform> CurrentPose;CurrentPose.SetNum(Size);
 for(int32 f=0;f<Count;++f){
  LabItems.Add(loadTransform());
  for(int32 b=0;b<Size;++b)CurrentPose[b]=loadTransform();
  if(Body)for(int32 b=0;b<Size;++b){
   const int32 pa=LabParents[b];
   FTransform rel=pa<0?CurrentPose[b]:CurrentPose[b].GetRelativeTransform(CurrentPose[pa]);
   if((Names[b]==TEXT("neck_01")&&!FParse::Param(FCommandLine::Get(),TEXT("HeadRig")))||Names[b]==TEXT("thigh_l")||Names[b]==TEXT("thigh_r"))rel.SetScale3D(FVector(.0001));
   Data.Add(rel);
  }
 }
 if(!FParse::Param(FCommandLine::Get(),TEXT("NoItem"))){
  UStaticMesh* Static=LoadObject<UStaticMesh>(nullptr,Rifle?TEXT("/Game/Weapons/Rifle/Meshes/SM_Rifle.SM_Rifle"):TEXT("/Game/Weapons/Pistol/Meshes/SM_Pistol.SM_Pistol"));
  if(!Static)return false;
  LabProp=NewObject<UStaticMeshComponent>(Rig->GetOwner(),TEXT("MotionProp"));
  Rig->GetOwner()->AddInstanceComponent(LabProp);
  LabProp->SetMobility(EComponentMobility::Movable);LabProp->SetStaticMesh(Static);
  LabProp->SetCastShadow(true);LabProp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
  LabProp->RegisterComponent();
 }
 UE_LOG(LogTemp,Display,TEXT("RELOAD SOURCE frames=%d bones=%d native=%d item=%d fps=%.2f"),Count,N,int(Body),int(LabProp!=nullptr),Fps);
 return true;
}
void AWatchMode::Choose(int32 Delta){
 if(!Clips.Num())return;
 if(Load(Clips[(Current+Delta+Clips.Num())%Clips.Num()]))Running=true;
}
void AWatchMode::Show(double T){
 if(!Rig||!Lens||N==0)return;
 const double U=FMath::Clamp(T*Fps,0.,double(Frames-1));
 int32 A=FMath::FloorToInt(U),B=FMath::Min(Frames-1,A+1);float Alpha=U-A;
 for(int j=0;j<N;++j){
  FTransform Tr;Tr.Blend(Data[A*N+j],Data[B*N+j],Alpha);
  // Hard discontinuities between an absent and a present hand must not
  // interpolate a fast phantom limb across the picture.
  if(FVector::DistSquared(Data[A*N+j].GetLocation(),Data[B*N+j].GetLocation())>100.*100.)Tr=Data[(Alpha<.5?A:B)*N+j];
  Rig->BoneSpaceTransforms[BoneMap[j]]=Tr;
 }
 if(LabProp&&LabItems.IsValidIndex(A)&&LabItems.IsValidIndex(B)){
  FTransform Prop;Prop.Blend(LabItems[A],LabItems[B],Alpha);LabProp->SetWorldTransform(Prop);
 }
 Rig->MarkRefreshTransformDirty();
 Rig->RefreshBoneTransforms();
 FVector Eye=FVector::ZeroVector;FRotator R(0.,-90.,0.);double Angle=Fov;
 if(Mode==1){Eye=FVector(-66.,-35.,18.);R=(FVector(0.,-40.,-4.)-Eye).Rotation();Angle=72.;}
 if(Mode==2){Eye=FVector(.01,1.,76.);R=(FVector(0.,-33.,-3.)-Eye).Rotation();Angle=62.;}
 if(Mode==3){Eye=FVector(0.,-102.,5.);R=(FVector(0.,-40.,-4.)-Eye).Rotation();Angle=82.;}
 // Dual01. Main optical frame in cm is (X, -Z, -Y). Keep exactly the same
 // actor, lights, item socket, sampling times and lens width for both passes.
 if(Mode==4){Eye=FVector(50.,-100.,0.);R=(FVector(0.,-50.,0.)-Eye).Rotation();}
 if(Mode==5){Eye=FVector(-50.,-100.,0.);R=(FVector(0.,-50.,0.)-Eye).Rotation();}
 if(Mode==6){Eye=FVector(0.,-100.,50.);R=(FVector(0.,-50.,0.)-Eye).Rotation();}
 if(Mode==7){Eye=FVector(63.,-74.,23.);R=(FVector(0.,-50.,0.)-Eye).Rotation();R.Roll=11.;}
 if(Mode==8){Eye=FVector(-52.,20.,14.);R=(FVector(0.,-48.,-3.)-Eye).Rotation();}
 if(Mode==9){Eye=FVector(-72.,-28.,9.);R=(FVector(0.,-48.,-3.)-Eye).Rotation();}
 if(Mode==10){Eye=FVector(44.,20.,7.);R=(FVector(0.,-53.,0.)-Eye).Rotation();}
 if(Mode==11){Eye=FVector(-73.,-10.,18.);R=(FVector(0.,-48.,-6.)-Eye).Rotation();}
 if(RoomPath.Num()>0){
  const int FrameIndex=FMath::Clamp(FMath::RoundToInt(U),0,RoomPath.Num()-1);
  const FTransform& Head=RoomPath[FrameIndex];
  if(Mode==0){
   Eye=Head.GetLocation();
   R=(Head.GetRotation()*FRotator(FParse::Param(FCommandLine::Get(),TEXT("TiltDown"))?-7.:0.,-90.,0.).Quaternion()).Rotator();
  }
  for(int j=0;j<RoomParts.Num();++j){
   if(PartKind[j]==4)RoomParts[j]->SetWorldTransform(RoomLocal[j]*Head);
   const bool Visible=(PartKind[j]==1||Mode!=0);
   if(RoomParts[j]->IsVisible()!=Visible)RoomParts[j]->SetVisibility(Visible);
  }
 }
 R.Yaw+=Yaw;R.Pitch=FMath::Clamp(R.Pitch+Pitch,-89.,89.);
 Lens->GetOwner()->SetActorLocationAndRotation(Eye,R);Lens->SetFieldOfView(FMath::Clamp(Angle*Zoom,18.,158.));
 if(DepthSensor){
  DepthSensor->FOVAngle=Lens->FieldOfView;
  DepthSensor->SetWorldLocationAndRotation(Eye,R);
 }
}
void AWatchMode::Record(){
 if(Pos==StartAt){
  const auto* PC=GetWorld()->GetFirstPlayerController();
  FVector View; FRotator Angles; PC->GetPlayerViewPoint(View,Angles);
  UE_LOG(LogTemp,Display,TEXT("HEAD03 CAMERA mode=%d XYZ=%.6f,%.6f,%.6f PYR=%.6f,%.6f,%.6f HFOV=%.6f"),
   Mode,View.X,View.Y,View.Z,Angles.Pitch,Angles.Yaw,Angles.Roll,Lens->FieldOfView);
 }
 // Independent playback readback. These camera transforms are only used by the scorer.
 {
  FVector View;FRotator Rot;
  GetWorld()->GetFirstPlayerController()->GetPlayerViewPoint(View,Rot);
  const FQuat Q=Rot.Quaternion();
  const FVector Vectors[]={View,Q.GetRightVector(),-Q.GetUpVector(),Q.GetForwardVector()};
  ViewProof.Append(reinterpret_cast<uint8*>(&Pos),4);
  for(const auto& V:Vectors){
   const double P[]={V.X,-V.Z,-V.Y};
   ViewProof.Append(reinterpret_cast<const uint8*>(P),24);
  }
  if(Pos+StepBy>=EndAt)FFileHelper::SaveArrayToFile(ViewProof,*(SessionFolder/TEXT("views.bin")));
 }
 Proof.Append(reinterpret_cast<uint8*>(&Pos),4);
 for(int32 B:BoneMap){
  const FTransform T=Rig->GetBoneTransform(B);const FVector X=T.GetTranslation();const FQuat Q=T.GetRotation();
  float Buf[]={float(X.X),float(X.Y),float(X.Z),float(Q.X),float(Q.Y),float(Q.Z),float(Q.W)};
  Proof.Append(reinterpret_cast<uint8*>(Buf),28);
 }
 if(Pos+StepBy>=EndAt)FFileHelper::SaveArrayToFile(Proof,*(SessionFolder/TEXT("poses.bin")));
}
void AWatchMode::OnFrame(int32 W,int32 H,const TArray<FColor>& Pixels){
 if(!Capture||Pos<StartAt||Pos>=EndAt||Prev==Pos)return;
 // Check the visible calibration background (and ignore the optional HUD).
 int32 Lit=0;
 for(int32 Row=H/5;Row<3*H/4;Row+=19){
  for(int32 Column=W/5;Column<4*W/5;Column+=19){
   FColor P=Pixels[Row*W+Column];if(P.B>17||P.G>17||P.R>21)++Lit;
  }
 }
 if(Lit<4){
  if(++BlackTries==1)UE_LOG(LogTemp,Warning,TEXT("HANDS: waiting for visible geometry at %d"),Pos);
  if(BlackTries>240){UE_LOG(LogTemp,Error,TEXT("HANDS: viewport is black"));FPlatformMisc::RequestExit(false);}
  return;
 }
 BlackTries=0;
 TArray64<uint8> Jpg;
 if(!FImageUtils::CompressImage(Jpg,TEXT("jpg"),FImageView(Pixels.GetData(),W,H),97))return;
 FString Name=SessionFolder/FString::Printf(TEXT("%06d.jpg"),Pos);
 if(!FFileHelper::SaveArrayToFile(Jpg,*Name)){UE_LOG(LogTemp,Error,TEXT("HANDS: failed to save frame"));FPlatformMisc::RequestExit(false);return;}
 if(DepthSensor&&DepthTarget){
  TArray<FLinearColor> Buffer;
  auto* Resource=DepthTarget->GameThread_GetRenderTargetResource();
  if(!Resource||!Resource->ReadLinearColorPixels(Buffer)||Buffer.Num()!=512*384){
   UE_LOG(LogTemp,Error,TEXT("HEAD03 depth read failure"));FPlatformMisc::RequestExit(false);return;
  }
  TArray<uint8> Depth;
  Depth.Reserve(Buffer.Num()*2);
  for(const auto& Pixel:Buffer){
   const uint16 MM=(Pixel.R>0.f&&Pixel.R<6500.f)?uint16(FMath::RoundToInt(10.f*Pixel.R)):0;
   Depth.Append(reinterpret_cast<const uint8*>(&MM),2);
  }
  if(!FFileHelper::SaveArrayToFile(Depth,*(SessionFolder/FString::Printf(TEXT("%06d.z16"),Pos)))){
   UE_LOG(LogTemp,Error,TEXT("HEAD03 cannot write depth"));FPlatformMisc::RequestExit(false);return;
  }
 }
 Record();Prev=Pos;
 if(Pos%120==0||Pos+StepBy>=EndAt)UE_LOG(LogTemp,Display,TEXT("PROOF frame %d at %.4f  %d x %d"),Pos,Clock,W,H);
}

void AWatchMode::Tick(float Dt){
 Super::Tick(Dt);
 if(Frames<=0||Complete)return;
 auto* C=GetWorld()->GetFirstPlayerController();if(!C)return;
 if(Capture){
  if(Pos>=StartAt&&Prev!=Pos){FScreenshotRequest::RequestScreenshot(false);return;}
  Pos+=Pos<StartAt?1:StepBy;
  if(Pos>=EndAt){Complete=true;UE_LOG(LogTemp,Display,TEXT("HANDS: saved %s"),*SessionFolder);FPlatformMisc::RequestExit(false);return;}
  Clock=FMath::Max(StartAt,Pos)/Fps;Show(Clock);
  if(Pos>=StartAt)FScreenshotRequest::RequestScreenshot(false);
  return;
 }
 auto Press=[C](const FKey& K){return C->WasInputKeyJustPressed(K);};
 Hint=FMath::Max(0.,Hint-Dt);
 if(Press(EKeys::Escape)){FPlatformMisc::RequestExit(false);return;}
 if(Press(EKeys::H)){Overlay=!Overlay;Hint=0.;}
 if(Press(EKeys::Tab)||Press(EKeys::F)||Press(EKeys::V)||Press(EKeys::L)||Press(EKeys::E))Hint=2.35;
 if(Press(EKeys::Tab))Choose(C->IsInputKeyDown(EKeys::LeftShift)?-1:1);
 if(Press(EKeys::V))Mode=(Mode+1)%5;
 if(Press(EKeys::Home)){Yaw=Pitch=0.;Zoom=1.;Mode=0;}
 if(Press(EKeys::R)){Clock=0.;Running=true;}
 if(Press(EKeys::SpaceBar)){if(Clock>=Duration)Clock=0.;Running=!Running;}
 if(Press(EKeys::Enter)){if(Clock>=Duration)Clock=0.;Running=true;}
 if(Press(EKeys::F))Rate=Rate==1.?.25:1.;
 if(Press(EKeys::L))Loop=!Loop;
 int Offset=Press(EKeys::Left)?-1:Press(EKeys::Right)?1:0;
 if(Offset){Running=false;Clock=FMath::Clamp(Clock+Offset*(C->IsInputKeyDown(EKeys::LeftShift)?5.:1./Fps),0.,(Frames-1)/Fps);}
 if(Press(EKeys::E)&&Marks.Num()){
  int Target=Marks[0];for(int M:Marks)if(M>Clock*Fps+1){Target=M;break;}
  Running=false;Clock=Target/Fps;
  UE_LOG(LogTemp,Display,TEXT("HANDS: review %d risk=%.3f"),Target,Risk[Target]);
 }
 if(C->IsInputKeyDown(EKeys::RightMouseButton)){
  float X,Y;C->GetInputMouseDelta(X,Y);Yaw=FMath::Clamp(Yaw+.09*X,-60.,60.);Pitch=FMath::Clamp(Pitch+.09*Y,-56.,56.);
 }
 if(Press(EKeys::MouseScrollUp))Zoom=FMath::Max(.23,Zoom*.86);
 if(Press(EKeys::MouseScrollDown))Zoom=FMath::Min(1.25,Zoom/.86);
 if(Running){
  Clock+=Dt*Rate;
  if(Clock>=Duration){
   UE_LOG(LogTemp,Display,TEXT("HANDS: played %s through %.4f"),*ClipPath,Duration);
   if(Verify){
    if(CheckAll&&Current>=0&&Current+1<Clips.Num())Choose(1);
    else{Complete=true;FPlatformMisc::RequestExit(false);return;}
   }
   else if(Loop)Clock=FMath::Fmod(Clock,Duration);
   else{Clock=(Frames-1)/Fps;Running=false;}
  }
 }
 Show(Clock);
}
void AReviewHUD::DrawHUD(){
 Super::DrawHUD();
 AWatchMode* M=GetWorld()->GetAuthGameMode<AWatchMode>();
 if(!M||!Canvas||(M->Capture&&!M->Overlay)||(!M->Overlay&&M->Hint<=0)||M->Frames<1)return;
 const float W=Canvas->SizeX,H=Canvas->SizeY,U=FMath::Clamp(W/1440.f,.64f,2.5f);
 const float X=.05f*W,Y=H-109*U,D=W-2*X;
 auto Label=[&](const FString& S,float Left,float Top,float Scale,FLinearColor Col){
  DrawText(S,Col,Left,Top,GEngine->GetMediumFont(),Scale*U,false);
 };
 const FLinearColor Teal(.14f,.83f,.73f,1),Body(.73f,.79f,.84f,1),Gold(1.,.52f,.20f,1);
 DrawRect(FLinearColor(.004f,.008f,.013f,.86f),X-16*U,Y-10*U,D+32*U,88*U);
 const int32 Frame=FMath::Clamp(FMath::RoundToInt(M->Clock*M->Fps),0,M->Frames-1);
 FString Name=FPaths::GetBaseFilename(M->ClipPath).Left(27);
 FString View=M->Mode==0?TEXT("POV"):M->Mode==1?TEXT("SIDE"):M->Mode==2?TEXT("TOP"):M->Mode==4?TEXT("RIGHT FRONT"):TEXT("FRONT");
 FString St=M->Running?TEXT("PLAY"):TEXT("PAUSE");
 Label(FString::Printf(TEXT("%s    /    %s    /    %s   %gx   %s"),*Name,*View,*St,M->Rate,M->Loop?TEXT("LOOP"):TEXT("")),X,Y,1.14f,Teal);
 Label(FString::Printf(TEXT("FRAME   %05d    /    %05d         %06.2f   /   %06.2f s"),Frame,M->Frames-1,M->Clock,M->Duration),X+D*.39f,Y,1.06f,Body);
 Label(M->Risk[Frame]>=.5f?TEXT("CHECK THIS POSE"):TEXT("AUTO HANDS"),X+D*.82f,Y,1.04f,M->Risk[Frame]>=.5f?Gold:Body);
 DrawRect(FLinearColor(.04f,.078f,.10f,1),X,Y+31*U,D,4*U);
 const float C=D/FMath::Max(M->Frames-1,1);
 DrawRect(Teal,X,Y+31*U,C*Frame,4*U);
 for(int Mark:M->Marks)DrawRect(Gold,X+C*Mark,Y+28*U,2*U,10*U);
 DrawRect(FLinearColor::White,X+C*Frame-1.5f*U,Y+26*U,3*U,14*U);
 Label(TEXT("SPACE   Pause       Arrows   Step       F   Slow       E   Next check       V   Camera       TAB   Next clip       H   Toggle info       ESC   Exit"),X,Y+52*U,1.02f,Body);
}

// Fixed wall targets and unmarked camera body. No output overlays.
// Static mesh materials, depth, occlusion and rasterization are native to the game viewport.
void AWatchMode::InitRoom(const FString& Name){
 UStaticMesh* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
 UStaticMesh* Barrel=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
 UMaterialInterface* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
 check(Cube&&Barrel&&Base);
 TMap<int32,UMaterialInstanceDynamic*> Colors;
 for(FVector P:{FVector(0.,-165.,75.),FVector(125.,-126.,32.),FVector(-125.,-126.,32.),FVector(92.,85.,55.),FVector(-85.,90.,55.)}){
  auto* Lamp=NewObject<UPointLightComponent>(Rig->GetOwner());
  Rig->GetOwner()->AddInstanceComponent(Lamp);
  Lamp->SetMobility(EComponentMobility::Movable); Lamp->SetCastShadows(false);
  Lamp->bUseInverseSquaredFalloff=false; Lamp->SetLightFalloffExponent(2.25f); Lamp->SetIntensity(1.55f);Lamp->SetAttenuationRadius(245.f);
  Lamp->SetLightColor(FLinearColor(1.f,.92f,.84f));
  Lamp->RegisterComponent();Lamp->SetWorldLocation(P);
 }
 TArray<FString> Lines;
 FFileHelper::LoadFileToStringArray(Lines,*Name);
 for(const auto& Line:Lines){
  TArray<FString> V;Line.ParseIntoArrayWS(V);
  if(V.Num()<9)continue;
  auto D=[&](int I){return FCString::Atod(*V[I]);};
  FVector P(D(2),D(3),D(4)); FQuat Q(D(5),D(6),D(7),D(8));Q.Normalize();
  if(V[0]==TEXT("pose")){
   RoomPath.Add(FTransform(Q,P));
   VisibilityMask.Add(int32(D(1)));
   continue;
  }
  check(V.Num()==13);
  int PartType=int32(D(0));check(PartType==1||PartType==4);
  auto* Part=NewObject<UStaticMeshComponent>(Rig->GetOwner());
  Rig->GetOwner()->AddInstanceComponent(Part);
  Part->SetMobility(EComponentMobility::Movable);Part->SetStaticMesh(D(12)>.5?Barrel:Cube);
  Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);
  int32 ColorId=int32(D(1));
  if(!Colors.Contains(ColorId)){
   auto* ColorMat=UMaterialInstanceDynamic::Create(Base,this);
   const FColor RGB((ColorId>>16)&255,(ColorId>>8)&255,ColorId&255);
   ColorMat->SetVectorParameterValue(TEXT("Color"),FLinearColor::FromSRGBColor(RGB));
   Colors.Add(ColorId,ColorMat);
  }
  Part->SetMaterial(0,Colors[ColorId]);
  Part->RegisterComponent();
  FTransform Local(Q,P,FVector(D(9),D(10),D(11))*.01);
  Part->SetWorldTransform(Local);
  RoomLocal.Add(Local);RoomParts.Add(Part);PartKind.Add(PartType);
 }
 UE_LOG(LogTemp,Display,TEXT("HEAD03 units=%d poses=%d"),RoomParts.Num(),RoomPath.Num());
 check(RoomPath.Num()==Frames);
}
