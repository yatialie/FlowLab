"""Independent Apple-style RGB-D laboratory: real scene Z in centimetres from a co-located UE scene capture."""
from pathlib import Path
root=Path(__file__).resolve().parents[6]
lab=root/'Hands/LensLab_Head03'
src=lab/'Stage/Source/NightShift'
old=lab.parent/'LensLab_Head02/Stage/Source/NightShift'
h=(old/'WatchMode.h').read_text(encoding='utf8').replace(' void InitRoom', ''' UPROPERTY(Transient) TObjectPtr<class USceneCaptureComponent2D> DepthSensor;
 UPROPERTY(Transient) TObjectPtr<class UTextureRenderTarget2D> DepthTarget;
 void InitRoom''')
(src/'WatchMode.h').write_text(h,encoding='utf8')
c=(old/'WatchMode.cpp').read_text(encoding='utf8').replace('HEAD02','HEAD03')
c=c.replace('#include "Engine/StaticMesh.h"','#include "Engine/StaticMesh.h"\n#include "Engine/TextureRenderTarget2D.h"\n#include "Components/SceneCaptureComponent2D.h"')
c=c.replace(' Hint=Capture||Verify?',r''' if(FParse::Param(Cmd,TEXT("FourThree"))){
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
 Hint=Capture||Verify?''')
c=c.replace(' if(RoomPath.Num()>0){',''' if(Mode==11){Eye=FVector(-73.,-10.,18.);R=(FVector(0.,-48.,-6.)-Eye).Rotation();}
 if(RoomPath.Num()>0){''')
c=c.replace('R=(Head.GetRotation()*FRotator(0.,-90.,0.).Quaternion()).Rotator();','R=(Head.GetRotation()*FRotator(FParse::Param(FCommandLine::Get(),TEXT("TiltDown"))?-7.:0.,-90.,0.).Quaternion()).Rotator();')
c=c.replace('void AWatchMode::Record(){','void AWatchMode::Record(){')
c=c.replace('Lens->SetFieldOfView(FMath::Clamp(Angle*Zoom,18.,158.));','''Lens->SetFieldOfView(FMath::Clamp(Angle*Zoom,18.,158.));
 if(DepthSensor){
  DepthSensor->FOVAngle=Lens->FieldOfView;
  DepthSensor->SetWorldLocationAndRotation(Eye,R);
 }''')
c=c.replace(' Record();Prev=Pos;',r''' if(DepthSensor&&DepthTarget){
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
 Record();Prev=Pos;''')
c=c.replace('// Ordinary room and unmarked camera body. No calibration overlays, tags, or grid.','// Fixed wall targets and unmarked camera body. No output overlays.')
(src/'WatchMode.cpp').write_text(c,encoding='utf8')
build=src/'NightShift.Build.cs'
build.write_text((old/build.name).read_text('utf8').replace('"ImageCore"', '"ImageCore","RenderCore","RHI"'),encoding='utf8')
print(src)

