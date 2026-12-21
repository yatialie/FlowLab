#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "WatchMode.generated.h"

UCLASS()
class NIGHTSHIFT_API AWatchMode : public AGameModeBase
{
 GENERATED_BODY()
public:
 AWatchMode();
 virtual void StartPlay() override;
 virtual void Tick(float DeltaSeconds) override;
private:
 TMap<FString,AActor*> Props;
 TArray<TArray<float>> Samples;
 TArray<double> Stops;
 class USkeletalMeshComponent* Rig=nullptr;
 class UAudioComponent* Sound=nullptr;
 class UCameraComponent* Lens=nullptr;
 double Clock=0., Goal=0., Speed=1.;
 bool IsNote=false, IsKey=false, Auto=false, Running=false, Rehearse=false;
 FVector InspectOffset=FVector::ZeroVector;
 double LookX=0.,LookY=0.;
 int32 CaptureFrame=-8;
 bool Capture=false;
 FString SessionFolder;
 void OnFrame(int32 W,int32 H,const TArray<FColor>& Pixels);
 double YawOffset=0., PitchOffset=0.;
 void Show(double Time);
 void StartAudio();
 void Next();
};
