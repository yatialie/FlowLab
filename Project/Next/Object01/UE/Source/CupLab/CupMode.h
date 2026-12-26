#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "CupMode.generated.h"

UCLASS()
class CUPLAB_API ACupHUD : public AHUD {
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

struct FCupClip {
    int32 Frames=0;
    double Fps=30;
    TArray<int32> Bones;
    TArray<FName> Names;
    TArray<FTransform> Poses;
};

struct FCupMotion {
    int32 Sensor=0,Valid=0,Depth=0,Phase=0;
    double Grip=0;
    FTransform Delta;
};

UCLASS()
class CUPLAB_API ACupMode : public AGameModeBase {
    GENERATED_BODY()
public:
    ACupMode();
    virtual void StartPlay() override;
    virtual void Tick(float DeltaSeconds) override;
private:
    friend class ACupHUD;
    class UPoseableMeshComponent* Rig=nullptr;
    class UCameraComponent* Lens=nullptr;
    class UProceduralMeshComponent* Cups[2]={};
    FCupClip Clip[2];
    TArray<FCupMotion> Motion;
    TArray<uint8> Proof;
    FString ProofDir,Stage,DataDir,Event,Fail;
    bool bFilm=false,bReplay=false,bLeft=false,bReady=false,bPaused=false,bHUD=true,bDone=false,bAttached=false;
    int32 Shot=-40,Written=-41,Frames=0,Stride=1,Slot=0,View=0,Phase=0,Step=0,SourceFrame=-1,Black=0;
    double Clock=0,Alpha=0,Gap=0,Zoom=1,Yaw=0,Pitch=0,AttachDelta=0,HoldingSeconds=0;
    FVector Base=FVector::ZeroVector;
    FTransform Relative=FTransform::Identity;
    bool ReadClip(const FString& Path,FCupClip& Out);
    bool ReadMotion(const FString& Path);
    void Arrange();
    void Change(int32 NewSlot);
    void Show();
    void Camera();
    void Act(const FKey& Key);
    void Script();
    void Record();
    void Screenshot(int32 Width,int32 Height,const TArray<FColor>& Pixels);
};
