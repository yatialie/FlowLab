#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GameFramework/GameModeBase.h"
#include "FlowBridge.generated.h"

UCLASS()
class FLOWBRIDGE_API UFlowBakeLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="FlowLab")
    static bool BakeCapture(class UAnimSequence* Output, class USkeletalMesh* Target, const FString& CaptureFile);
};

UCLASS()
class FLOWBRIDGE_API AFlowReviewMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    AFlowReviewMode();
    virtual void StartPlay() override;
    virtual void Tick(float Seconds) override;
private:
    UPROPERTY() TObjectPtr<class USkeletalMeshComponent> Rig;
    UPROPERTY() TObjectPtr<class UAnimSequence> Take;
    int32 Frame=-28, Recorded=-1, Count=0, Dark=0;
    double Rate=30., Clock=0.;
    bool Running=true, Capture=false, Hands=false;
    UPROPERTY() TObjectPtr<class ACameraActor> Eyes;
    UPROPERTY() TObjectPtr<class UStaticMeshComponent> Prop;
    TArray<FString> Tests; TArray<FTransform> Sockets;
    int32 Entry=-1;
    bool MaskHands=false;
    bool NextTest();
    void UpdateProp();
    void WritePose();
    FString Destination;
    void Seek(int32 Index);
    void OnFrame(int32 Width,int32 Height,const TArray<FColor>& Pixels);
};


