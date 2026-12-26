"""Generate the isolated UE module from the prior board test. No baseline writes."""
from pathlib import Path
root=Path(__file__).resolve().parents[6]
lab=root/'Hands/LensLab_Head01'
src=lab/'Stage/Source/NightShift'
old=lab.parent/'LensLab_Dual02/Stage/Source/NightShift'
h=(old/'WatchMode.h').read_text(encoding='utf8')
h=h.replace(' void InitBoard', ''' TArray<int32> PartKind, VisibilityMask;
 TArray<uint8> ViewProof;
 void InitBoard''')
(src/'WatchMode.h').write_text(h,encoding='utf8')
c=(old/'WatchMode.cpp').read_text(encoding='utf8')
c=c.replace('Names[b]==TEXT("neck_01")||','(Names[b]==TEXT("neck_01")&&!FParse::Param(FCommandLine::Get(),TEXT("HeadRig")))||')
c=c.replace('TEXT("Survey=")','TEXT("HeadScene=")').replace('DUAL02 CAMERA','HEAD01 CAMERA')
i=c.index(' if(BoardPath.Num()>0)');j=c.index(' R.Yaw+=Yaw;',i)
c=c[:i]+r''' if(BoardPath.Num()>0){
  const int FrameIndex=FMath::Clamp(FMath::RoundToInt(U),0,BoardPath.Num()-1);
  const FTransform& Head=BoardPath[FrameIndex];
  if(Mode==0){
   Eye=Head.GetLocation();
   R=(Head.GetRotation()*FRotator(0.,-90.,0.).Quaternion()).Rotator();
  }
  for(int j=0;j<BoardParts.Num();++j){
   if(PartKind[j]!=1)BoardParts[j]->SetWorldTransform(BoardLocal[j]*Head);
   const bool Visible=(PartKind[j]==1)?(VisibilityMask[FrameIndex]&1)!=0:
                 (Mode!=0&&(PartKind[j]==4||(VisibilityMask[FrameIndex]&2)!=0));
   if(BoardParts[j]->IsVisible()!=Visible)BoardParts[j]->SetVisibility(Visible);
  }
 }
'''+c[j:]
c=c.replace(' Proof.Append(reinterpret_cast<uint8*>(&Pos),4);',r''' // Independent playback readback. These camera transforms are only used by the scorer.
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
 Proof.Append(reinterpret_cast<uint8*>(&Pos),4);''')
c=c[:c.index('// A physical, double-sided board.')]
c+=r'''// Fixed room targets and a rigid marker crown attached to the camera housing.
// Static mesh materials, depth, occlusion and rasterization are native to the game viewport.
void AWatchMode::InitBoard(const FString& Name){
 UStaticMesh* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
 UStaticMesh* Barrel=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
 UMaterialInterface* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
 check(Cube&&Barrel&&Base);
 const FLinearColor Tint[]={FLinearColor(.0001f,.0001f,.0001f),FLinearColor::White,
   FLinearColor(.025f,.038f,.045f), FLinearColor(.016f,.34f,.27f),FLinearColor(.026f,.07f,.13f)};
 UMaterialInstanceDynamic* Colors[5];
 for(int j=0;j<5;++j){
  Colors[j]=UMaterialInstanceDynamic::Create(Base,this);
  Colors[j]->SetVectorParameterValue(TEXT("Color"),Tint[j]);
 }
 TArray<FString> Lines;
 FFileHelper::LoadFileToStringArray(Lines,*Name);
 for(const auto& Line:Lines){
  TArray<FString> V;Line.ParseIntoArrayWS(V);
  if(V.Num()<9)continue;
  auto D=[&](int I){return FCString::Atod(*V[I]);};
  FVector P(D(2),D(3),D(4)); FQuat Q(D(5),D(6),D(7),D(8));Q.Normalize();
  if(V[0]==TEXT("pose")){
   BoardPath.Add(FTransform(Q,P));
   VisibilityMask.Add(int32(D(1)));
   continue;
  }
  check(V.Num()==13);
  int PartType=int32(D(0));
  auto* Part=NewObject<UStaticMeshComponent>(Rig->GetOwner());
  Rig->GetOwner()->AddInstanceComponent(Part);
  Part->SetMobility(EComponentMobility::Movable);Part->SetStaticMesh(D(12)>.5?Barrel:Cube);
  Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCastShadow(false);
  Part->SetMaterial(0,Colors[int32(D(1))]);
  Part->RegisterComponent();
  FTransform Local(Q,P,FVector(D(9),D(10),D(11))*.01);
  Part->SetWorldTransform(Local);
  BoardLocal.Add(Local);BoardParts.Add(Part);PartKind.Add(PartType);
 }
 UE_LOG(LogTemp,Display,TEXT("HEAD01 units=%d poses=%d"),BoardParts.Num(),BoardPath.Num());
 check(BoardPath.Num()==Frames);
}
'''
(src/'WatchMode.cpp').write_text(c,encoding='utf8')
print(src)

