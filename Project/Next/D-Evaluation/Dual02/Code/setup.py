"""Stage delta and calibration geometry. Paths always target Dual02."""
from pathlib import Path
import cv2, numpy as np, sys, shutil
code=Path(__file__).resolve().parent
root=code.parents[4]
L=root/'Hands/LensLab_Dual02'
old=L.parent/'LensLab_Dual01'
S=L/'Scripts'
src='Stage/Source/NightShift'
for name in ['WatchMode.cpp','WatchMode.h']:
 s=(old/src/name).read_text('utf-8-sig')
 if name.endswith('.h'):
  s=s.replace(' bool LabNative', ''' TArray<class UStaticMeshComponent*> BoardParts;
 TArray<FTransform> BoardLocal, BoardPath;
 void InitBoard(const FString& Name);
 bool LabNative''')
 else:
  s='#include "WatchMode.h"\n#include "Materials/MaterialInstanceDynamic.h"\n'+s.split('\n',1)[1]
  s=s.replace(' Hint=Capture||Verify', ''' FString Setup;
 if(FParse::Value(Cmd,TEXT("Survey="),Setup))InitBoard(Setup);
 Hint=Capture||Verify''')
  s=s.replace(' R.Yaw+=Yaw;', ''' if(Mode==5){Eye=FVector(-50.,-100.,0.);R=(FVector(0.,-50.,0.)-Eye).Rotation();}
 if(Mode==6){Eye=FVector(0.,-100.,50.);R=(FVector(0.,-50.,0.)-Eye).Rotation();}
 if(Mode==7){Eye=FVector(63.,-74.,23.);R=(FVector(0.,-50.,0.)-Eye).Rotation();R.Roll=11.;}
 if(BoardPath.Num()>0){
  const FTransform& Transform=BoardPath[FMath::Min(A,BoardPath.Num()-1)];
  for(int j=0;j<BoardParts.Num();++j)BoardParts[j]->SetWorldTransform(BoardLocal[j]*Transform);
 }
 R.Yaw+=Yaw;''').replace('DUAL01 CAMERA','DUAL02 CAMERA')
  s+=r'''
// A physical, double-sided board. Rendered as meshes in the same viewport as the actor.
void AWatchMode::InitBoard(const FString& Name){
 Rig->SetVisibility(false);
 if(LabProp)LabProp->SetVisibility(false);
 UStaticMesh* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
 UMaterialInterface* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
 check(Cube&&Base);
 UMaterialInstanceDynamic* Colors[2];
 for(int j=0;j<2;++j){
  Colors[j]=UMaterialInstanceDynamic::Create(Base,this);
  float V=j?1.f:0.0001f;
  Colors[j]->SetVectorParameterValue(TEXT("Color"),FLinearColor(V,V,V));
 }
 TArray<FString> Lines;
 FFileHelper::LoadFileToStringArray(Lines,*Name);
 for(const auto& Line:Lines){
  TArray<FString> V;Line.ParseIntoArrayWS(V);
  if(V.Num()!=7)continue;
  auto D=[&](int I){return FCString::Atod(*V[I]);};
  FVector P(D(1),D(2),D(3));
  if(V[0]==TEXT("pose")){
   BoardPath.Add(FTransform(FRotator(D(4),D(5),D(6)),P));
   continue;
  }
  auto* Part=NewObject<UStaticMeshComponent>(Rig->GetOwner());
  Rig->GetOwner()->AddInstanceComponent(Part);
  Part->SetMobility(EComponentMobility::Movable);Part->SetStaticMesh(Cube);
  Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);
  Part->SetMaterial(0,Colors[V[0]==TEXT("white")?1:0]);
  Part->RegisterComponent();
  BoardLocal.Add(FTransform(FQuat::Identity,P,FVector(D(4),D(5),D(6))*.01));
  BoardParts.Add(Part);
 }
 UE_LOG(LogTemp,Display,TEXT("BOARD tiles=%d poses=%d"),BoardParts.Num(),BoardPath.Num());
 check(BoardPath.Num()>0);
}
'''
 (L/src/name).write_text(s,encoding='utf8')
dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
lines=['white 0 0 0 24 0.36 18']
for face in range(2):
 sign=1-2*face
 for idx in range(12):
  mask=cv2.aruco.generateImageMarker(dictionary,idx+12*face,6)
  for row in range(6):
   edges=np.where(np.diff(np.r_[0,(mask[row]==0)*1,0]))[0]
   for left,right in edges.reshape(-1,2):
    x=((idx%4-1.5)*6+((left+right)*.5-3)*.75)*sign
    z=(1-idx//4)*6+(2.5-row)*.75
    lines.append(f'black {x} {sign*.19} {z} {(right-left)*.75} .02 .75')
rng=np.random.default_rng(233)
for i in range(16):
 p=np.array([0.,-50.,0.,0.,0.,0.])
 if i:p+=rng.uniform(-1,1,6)*[9,8,6,15,16,15]
 lines.append('pose '+' '.join('%.6f'%x for x in p))
(L/'Inputs/board.txt').write_text('\n'.join(lines)+'\n')
print(root,L,len(lines))

