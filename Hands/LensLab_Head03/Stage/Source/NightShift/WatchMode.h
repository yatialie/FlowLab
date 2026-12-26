#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "WatchMode.generated.h"

UCLASS()
class NIGHTSHIFT_API AReviewHUD : public AHUD
{
 GENERATED_BODY()
public:
 virtual void DrawHUD() override;
};
UCLASS()
class NIGHTSHIFT_API AWatchMode : public AGameModeBase
{
 GENERATED_BODY()
public:
 AWatchMode();
 virtual void StartPlay() override;
 virtual void Tick(float DeltaSeconds) override;
private:
 friend class AReviewHUD;
 bool Overlay=false;
 double Hint=0.;
 class UPoseableMeshComponent* Rig=nullptr;
 class UCameraComponent* Lens=nullptr;
 TArray<FTransform> Data;
 TArray<float> Risk;
 TArray<int32> BoneMap,HandSide,Marks;
 TArray<FString> Names,Clips;
 FString ClipPath,SessionFolder;
 TArray<uint8> Proof;
 double Fps=30.,Fov=85.,Aspect=16./9.,Clock=0.,Rate=1.,Duration=0.;
 int32 BlackTries=0,Frames=0,N=0,StartAt=0,EndAt=0,StepBy=1,Mode=0,Pos=-1,Current=0,Prev=-1;
 bool Running=true,Loop=false,Capture=false,Verify=false,Complete=false,CheckAll=false;
 double Yaw=0.,Pitch=0.,Zoom=1.;
 TArray<class UStaticMeshComponent*> RoomParts;
 TArray<FTransform> RoomLocal, RoomPath;
 TArray<int32> PartKind, VisibilityMask;
 TArray<uint8> ViewProof;
 UPROPERTY(Transient) TObjectPtr<class USceneCaptureComponent2D> DepthSensor;
 UPROPERTY(Transient) TObjectPtr<class UTextureRenderTarget2D> DepthTarget;
 void InitRoom(const FString& Name);
 bool LabNative=false;
 class UStaticMeshComponent* LabProp=nullptr;
 TArray<FTransform> LabItems;
 TArray<int32> LabParents;
 bool LoadFixture(const FString& Path,bool Body);
 void Show(double T);
 void OnFrame(int32 W,int32 H,const TArray<FColor>& Pixels);
 void Record();
 bool Load(const FString& Path);
 void Choose(int32 Delta);
};