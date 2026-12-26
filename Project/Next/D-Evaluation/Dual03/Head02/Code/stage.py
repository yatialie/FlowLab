"""Create a marker-free UE laboratory from the previous camera logger and renderer."""
from pathlib import Path
root=Path(__file__).resolve().parents[6]
lab=root/'Hands/LensLab_Head02'
src=lab/'Stage/Source/NightShift'
old=lab.parent/'LensLab_Head01/Stage/Source/NightShift'
def rename(s):
 return s.replace("Board","Room").replace("HEAD01","HEAD02").replace("HeadScene=","PlainScene=")
h=(old/'WatchMode.h').read_text(encoding='utf8')
(src/'WatchMode.h').write_text(rename(h),encoding='utf8')
c=(old/'WatchMode.cpp').read_text(encoding='utf8')
c=c.replace('#include "Engine/StaticMesh.h"','#include "Engine/StaticMesh.h"\n#include "Engine/StaticMeshActor.h"\n#include "Components/PointLightComponent.h"')
c=c.replace('  if(auto* Cam=Cast<ACameraActor>', '''  if(auto* OldGrid=Cast<AStaticMeshActor>(*It)){OldGrid->SetActorHiddenInGame(true); OldGrid->SetActorEnableCollision(false);}
  if(auto* Cam=Cast<ACameraActor>''')
c=c.replace(' if(BoardPath.Num()>0){',''' if(Mode==8){Eye=FVector(-52.,20.,14.);R=(FVector(0.,-48.,-3.)-Eye).Rotation();}
 if(Mode==9){Eye=FVector(-72.,-28.,9.);R=(FVector(0.,-48.,-3.)-Eye).Rotation();}
 if(Mode==10){Eye=FVector(44.,20.,7.);R=(FVector(0.,-53.,0.)-Eye).Rotation();}
 if(BoardPath.Num()>0){''')
c=c.replace('   if(PartKind[j]!=1)BoardParts[j]->SetWorldTransform(BoardLocal[j]*Head);','   if(PartKind[j]==4)BoardParts[j]->SetWorldTransform(BoardLocal[j]*Head);')
i=c.index('   const bool Visible=(PartKind')
j=c.index('   if(BoardParts[j]->IsVisible',i)
c=c[:i]+'''   const bool Visible=(PartKind[j]==1||Mode!=0);
'''+c[j:]
c=c.replace('// Fixed room targets and a rigid marker crown attached to the camera housing.','// Ordinary room and unmarked camera body. No calibration overlays, tags, or grid.')
a=c.index(' const FLinearColor Tint[]=')
b=c.index(' TArray<FString> Lines;',a)
c=c[:a]+''' TMap<int32,UMaterialInstanceDynamic*> Colors;
 for(FVector P:{FVector(0.,-165.,75.),FVector(125.,-126.,32.),FVector(-125.,-126.,32.),FVector(92.,85.,55.),FVector(-85.,90.,55.)}){
  auto* Lamp=NewObject<UPointLightComponent>(Rig->GetOwner());
  Rig->GetOwner()->AddInstanceComponent(Lamp);
  Lamp->SetMobility(EComponentMobility::Movable); Lamp->SetCastShadows(false);
  Lamp->bUseInverseSquaredFalloff=false; Lamp->SetLightFalloffExponent(2.25f); Lamp->SetIntensity(1.55f);Lamp->SetAttenuationRadius(245.f);
  Lamp->SetLightColor(FLinearColor(1.f,.92f,.84f));
  Lamp->RegisterComponent();Lamp->SetWorldLocation(P);
 }
'''+c[b:]
c=c.replace('  Part->SetMaterial(0,Colors[int32(D(1))]);','''  int32 ColorId=int32(D(1));
  if(!Colors.Contains(ColorId)){
   auto* ColorMat=UMaterialInstanceDynamic::Create(Base,this);
   const FColor RGB((ColorId>>16)&255,(ColorId>>8)&255,ColorId&255);
   ColorMat->SetVectorParameterValue(TEXT("Color"),FLinearColor::FromSRGBColor(RGB));
   Colors.Add(ColorId,ColorMat);
  }
  Part->SetMaterial(0,Colors[ColorId]);''')
c=c.replace('  int PartType=int32(D(0));','  int PartType=int32(D(0));check(PartType==1||PartType==4);')
(src/'WatchMode.cpp').write_text(rename(c),encoding='utf8')
print(src)

