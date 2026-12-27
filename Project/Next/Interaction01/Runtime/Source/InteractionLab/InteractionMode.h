#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "InteractionMode.generated.h"

UCLASS()
class INTERACTIONLAB_API AInteractionKeys : public APlayerController {
    GENERATED_BODY()
public:
    virtual bool InputKey(const FInputKeyEventArgs& Params) override;
};

UCLASS()
class INTERACTIONLAB_API AInteractionHud : public AHUD {
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

struct FInteractionSample {
    FTransform Prop = FTransform::Identity;
    uint8 Owner = 0, Hands = 0; // L=1, R=2. Ownership is evidence, never an instruction to attach.
    bool Visible = false, Gate = false;
    float Risk = 0;
};

struct FInteractionTake {
    TArray<FInteractionSample> Samples;
    TArray<int32> Bones, Parent;
    TArray<FName> Names;
    TArray<FTransform> Local;
    FVector Size = FVector::ZeroVector;
    FColor Color = FColor::White;
    double Fps = 0;
    bool Cylinder = false, Partial = false;
    // Optional evidence plane n dot p = d, in the same world frame as the clip.
    FVector SupportNormal = FVector::UpVector;
    double SupportOffset = 0;
    FString SupportSource;
    double Clearance(const FTransform& Target) const;
    bool Load(const FString& Path, class UPoseableMeshComponent* Skin, FString& Problem);
    FTransform Global(int32 Frame, int32 Bone) const;
};

enum class EInteractionStep : uint8 { Ready, Playing, Waiting, Finished, Replay };

UCLASS()
class INTERACTIONLAB_API AInteractionMode : public AGameModeBase {
    GENERATED_BODY()
public:
    AInteractionMode();
    virtual void StartPlay() override;
    virtual void Tick(float DeltaSeconds) override;
private:
    friend class AInteractionHud;
    friend class AInteractionKeys;
    class UPoseableMeshComponent* Rig = nullptr;
    class UProceduralMeshComponent* Prop = nullptr;
    class UCameraComponent* Camera = nullptr;
    FInteractionTake Take;
    struct FShotPlan { FVector Focus; double Range; };
    TArray<FShotPlan> Plans;
    FBox Workspace = FBox(ForceInit);
    double BaseYaw = 0, Yaw = 0, Pitch = 0, Zoom = 1;
    int32 View = 0, Frame = 0, GateNumber = 0;
    bool Paused = false, SkipAdvance = false, Hud = true, Ready = false, Finished = false;
    EInteractionStep State = EInteractionStep::Ready;
    double Clock = 0;
    FString Proof, Event;
    TArray<uint8> BonesOut;
    FString RuntimeRows, CameraRows;
    int32 Shot = -1, Written = -1, Warmup = 32, Retries = 0;
    int32 TestStage = 0, WaitTicks = 0;
    bool Capturing = false, Appearance = false;
    bool IsReplay() const { return State == EInteractionStep::Replay; }
    void Stop(const FString& Reason);
    void Arrange();
    void PlanViews();
    void Show();
    void Reset();
    void Enter(int32 At);
    void Advance(double Dt);
    void Act(const FKey& K);
    void Inject(const FKey& K);
    bool Exercise();
    bool BeginRecord();
    void Readback();
    void Screenshot(int32 Width, int32 Height, const TArray<FColor>& Pixels);
    void Flush();
};
