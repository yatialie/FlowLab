#include "InteractionMode.h"
#include "Modules/ModuleManager.h"
#include "Engine/Engine.h"
#include "Engine/Canvas.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Components/PoseableMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "ProceduralMeshComponent.h"
#include "Misc/CommandLine.h"
#include "UnrealClient.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, InteractionLab, "InteractionLab");

namespace Interaction {
const TCHAR* Status(EInteractionStep Step) {
    static const TCHAR* labels[]={TEXT("READY"),TEXT("PLAYING"),TEXT("WAIT"),TEXT("DONE"),TEXT("REPLAY")};
    return labels[int(Step)];
}
const TCHAR* Owner(uint8 Mask) {
    static const TCHAR* values[]={TEXT("-"),TEXT("L"),TEXT("R"),TEXT("LR")};
    return values[Mask];
}
}

bool AInteractionKeys::InputKey(const FInputKeyEventArgs& Params) {
    auto* mode=GetWorld()->GetAuthGameMode<AInteractionMode>();
    if (mode && mode->Ready && Params.Event==IE_Pressed) {
        auto key=Params.Key;
        if (key==EKeys::Escape) { FPlatformMisc::RequestExit(false); return true; }
        if (key==EKeys::E || key==EKeys::SpaceBar || key==EKeys::X || key==EKeys::R ||
            key==EKeys::V || key==EKeys::H || key==EKeys::Home || key==EKeys::Left || key==EKeys::Right ||
            key==EKeys::MouseScrollUp || key==EKeys::MouseScrollDown) {
            mode->Act(key);
            return true;
        }
    }
    return Super::InputKey(Params);
}

AInteractionMode::AInteractionMode() {
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PrePhysics;
    DefaultPawnClass=nullptr;
    PlayerControllerClass=AInteractionKeys::StaticClass();
    HUDClass=AInteractionHud::StaticClass();
}

void AInteractionMode::Stop(const FString& Reason) {
    Finished=true;
    UE_LOG(LogTemp,Error,TEXT("INTERACTION FAILED %s"),*Reason);
    FPlatformMisc::RequestExit(false);
}

void AInteractionMode::StartPlay() {
    Super::StartPlay();
    SetActorHiddenInGame(false);
    const auto* cmd=FCommandLine::Get();
    FString clipPath,problem;
    if (!FParse::Value(cmd,TEXT("InteractionClip="),clipPath)) { Stop(TEXT("Missing manifest")); return; }
    Capturing=FParse::Value(cmd,TEXT("InteractionProof="),Proof);
    if (FParse::Param(cmd,TEXT("InteractionReplay"))) State=EInteractionStep::Replay;
    Hud=!(Capturing && IsReplay());
    auto* pc=GetWorld()->GetFirstPlayerController();
    auto* cam=GetWorld()->SpawnActor<ACameraActor>();
    if (!pc || !cam) { Stop(TEXT("No viewport")); return; }
    Camera=cam->GetCameraComponent();
    Camera->SetConstraintAspectRatio(false);
    Camera->bOverrideAspectRatioAxisConstraint=true;
    Camera->SetAspectRatioAxisConstraint(AspectRatio_MaintainXFOV);
    pc->bAutoManageActiveCameraTarget=false;
    pc->SetViewTarget(cam);
    auto* skin=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Watch/SK_Contour8.SK_Contour8"));
    if (!skin) { Stop(TEXT("Missing hand rig")); return; }
    Rig=NewObject<UPoseableMeshComponent>(this,TEXT("Performer"));
    AddInstanceComponent(Rig);
    Rig->SetMobility(EComponentMobility::Movable);
    Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Rig->SetSkinnedAssetAndUpdate(skin,true);
    Rig->SetCastShadow(true);
    Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Rig->RegisterComponent();
    Rig->AddTickPrerequisiteActor(this);
    if (!Take.Load(clipPath,Rig,problem)) { Stop(problem); return; }
    PlanViews();
    Rig->SetBoundsScale(float(18+Workspace.GetCenter().Size()/8+Workspace.GetExtent().Size()/8));
    Arrange();
    if (Finished) return;
    if (Capturing && !BeginRecord()) { Stop(TEXT("Missing or nonempty recording destination")); return; }
    Ready=true;
    Show();
    UE_LOG(LogTemp,Display,TEXT("INTERACTION READY mode=%s frames=%d fps=%.9f partial=%d input=%s"),
        Interaction::Status(State),Take.Samples.Num(),Take.Fps,int(Take.Partial),*clipPath);
}

void AInteractionMode::Reset() {
    State=IsReplay()?EInteractionStep::Replay:EInteractionStep::Ready;
    Clock=0; Frame=0; GateNumber=0;
    Paused=false; SkipAdvance=true;
}

void AInteractionMode::Enter(int32 At) {
    // Gating belongs to interactive playback only. Even a slow tick cannot skip a gate.
    Frame=At;
    if (Take.Samples[At].Gate) {
        State=EInteractionStep::Waiting;
        Clock=At/Take.Fps;
        ++GateNumber;
    } else if (At+1==Take.Samples.Num()) {
        State=EInteractionStep::Finished;
        Clock=At/Take.Fps;
    }
}

void AInteractionMode::Act(const FKey& Key) {
    Event=Key.ToString();
    bool accepted=true;
    if (Key==EKeys::R) { Reset(); View=0; Yaw=Pitch=0; Zoom=1; }
    else if (Key==EKeys::X) {
        if (IsReplay()) accepted=false;
        else Reset();
    }
    else if (Key==EKeys::SpaceBar) Paused=!Paused;
    else if (Key==EKeys::H) Hud=!Hud;
    else if (Key==EKeys::V) { View=(View+1)%3; Yaw=Pitch=0; Zoom=1; }
    else if (Key==EKeys::Home) { View=0; Yaw=Pitch=0; Zoom=1; }
    else if (Key==EKeys::MouseScrollUp || Key==EKeys::MouseScrollDown)
        Zoom=FMath::Clamp(Zoom*(Key==EKeys::MouseScrollUp?.92:1./.92),.45,1.9);
    else if (Key==EKeys::Left || Key==EKeys::Right) {
        if (!IsReplay() || Capturing) accepted=false;
        else {
            Paused=true;
            Frame=FMath::Clamp(Frame+(Key==EKeys::Left?-1:1),0,Take.Samples.Num()-1);
            Clock=Frame/Take.Fps;
        }
    }
    else if (Key==EKeys::E) {
        if (Paused || IsReplay()) accepted=false;
        else if (State==EInteractionStep::Ready || State==EInteractionStep::Finished) {
            Reset(); State=EInteractionStep::Playing; Enter(0);
        } else if (State==EInteractionStep::Waiting) {
            State=Frame+1==Take.Samples.Num()?EInteractionStep::Finished:EInteractionStep::Playing;
            SkipAdvance=true;
        } else accepted=false;
    }
    if (!accepted) Event+=TEXT("_ignored");
    UE_LOG(LogTemp,Display,TEXT("INTERACTION KEY %s output=%d frame=%d state=%s"),
        *Event,Shot,Frame,Interaction::Status(State));
}

void AInteractionMode::Advance(double Dt) {
    if (Paused) return;
    if (SkipAdvance) { SkipAdvance=false; return; }
    if (IsReplay()) {
        Clock=FMath::Fmod(Clock+Dt, Take.Samples.Num()/Take.Fps);
        Frame=FMath::Clamp(FMath::FloorToInt(Clock*Take.Fps+1e-7),0,Take.Samples.Num()-1);
        return;
    }
    if (State!=EInteractionStep::Playing) return;
    Clock+=Dt;
    const int32 last=Take.Samples.Num()-1;
    const int32 target=FMath::Min(last,FMath::FloorToInt(Clock*Take.Fps+1e-7));
    while (State==EInteractionStep::Playing && Frame<target) Enter(Frame+1);
}

void AInteractionMode::Show() {
    const auto& s=Take.Samples[Frame];
    for (int k=0;k<Take.Bones.Num();k++)
        Rig->BoneSpaceTransforms[Take.Bones[k]]=Take.Local[Frame*Take.Bones.Num()+k];
    // Mask the whole branch, including its sleeve. Never interpolate across lost hands.
    auto visibility=[&](const TCHAR* root,bool on) {
        const FName name(root);
        if (on && Rig->IsBoneHiddenByName(name)) Rig->UnHideBoneByName(name);
        if (!on && !Rig->IsBoneHiddenByName(name)) Rig->HideBoneByName(name,PBO_None);
    };
    visibility(TEXT("forearm_L"),(s.Hands&1)!=0);
    visibility(TEXT("forearm_R"),(s.Hands&2)!=0);
    Rig->SetVisibility(s.Hands!=0);
    Rig->MarkRefreshTransformDirty();
    Rig->RefreshBoneTransforms();
    Prop->SetWorldTransform(s.Prop);
    Prop->SetVisibility(s.Visible);
    const auto& plan=Plans[Frame];
    FRotator look(FMath::Clamp((View==2?-69.:-26.)+Pitch,-86.,-2.),
                  BaseYaw+(View==1?92.:View==2?27.:0.)+Yaw,0);
    Camera->GetOwner()->SetActorLocationAndRotation(plan.Focus-look.Vector()*plan.Range,look);
    Camera->SetFieldOfView(float(46*Zoom));
}

void AInteractionMode::Inject(const FKey& Key) {
    auto* pc=GetWorld()->GetFirstPlayerController();
    auto* viewport=GetWorld()->GetGameViewport()->Viewport;
    for (bool down:{true,false})
        pc->InputKey(FInputKeyEventArgs(viewport,FInputDeviceId::CreateFromInternalId(0),Key,
            down?IE_Pressed:IE_Released,down?1.f:0.f,false,FPlatformTime::Cycles64()));
}

bool AInteractionMode::Exercise() {
    // Smoke-test the real controller. Events depend on the live state, not source timestamps.
    switch (TestStage) {
        case 0: ++TestStage; break;
        case 1: Inject(EKeys::E); ++TestStage; break;
        case 2: Inject(EKeys::SpaceBar); ++TestStage; break;
        case 3: Inject(EKeys::E); ++TestStage; break;
        case 4: Inject(EKeys::SpaceBar); ++TestStage; break;
        case 5: Inject(EKeys::X); ++TestStage; break;
        case 6: Inject(EKeys::E); ++TestStage; break;
        case 7:
            if (State==EInteractionStep::Playing) {
                if (WaitTicks==0) Inject(EKeys::E);
                ++WaitTicks;
            } else if (State==EInteractionStep::Waiting) {
                if (WaitTicks>0) WaitTicks=0;
                if (--WaitTicks <= -FMath::Max(2,FMath::RoundToInt(Take.Fps*(.4+.2*(GateNumber%2))))) {
                    Inject(EKeys::E); WaitTicks=0;
                }
            } else if (State==EInteractionStep::Finished) { ++TestStage; }
            else { Stop(TEXT("Controller did not start")); return false; }
            break;
        case 8: Inject(EKeys::E); ++TestStage; break;
        case 9: Inject(EKeys::R); ++TestStage; break;
        default: return false;
    }
    return true;
}

void AInteractionMode::Tick(float Dt) {
    Super::Tick(Dt);
    if (!Ready || Finished) return;
    if (Capturing) {
        if (Warmup>0) { --Warmup; return; }
        if (Shot!=Written) {
            if (++Retries>180) { Stop(TEXT("Screenshot timeout")); return; }
            FScreenshotRequest::RequestScreenshot(false); return;
        }
        ++Shot; Event=TEXT("-");
        if (IsReplay()) {
            if (Shot>=Take.Samples.Num()) { Flush(); return; }
            Frame=Shot; Clock=Frame/Take.Fps;
        } else {
            if (!Exercise()) { if (!Finished) Flush(); return; }
            Advance(1./Take.Fps);
        }
        Show();
        Readback();
        Retries=0;
        FScreenshotRequest::RequestScreenshot(false);
    } else {
        auto* pc=GetWorld()->GetFirstPlayerController();
        if (pc && pc->IsInputKeyDown(EKeys::RightMouseButton)) {
            float dx=0,dy=0; pc->GetInputMouseDelta(dx,dy);
            Yaw+=.18*dx;
            Pitch=FMath::Clamp(Pitch+.18*dy,-65.,65.);
        }
        Advance(Dt);
        Show();
    }
}

void AInteractionHud::DrawHUD() {
    Super::DrawHUD();
    auto* g=GetWorld()->GetAuthGameMode<AInteractionMode>();
    if (!Canvas || !g || !g->Ready) return;
    const float scale=FMath::Max(.6f,Canvas->SizeX/1600.f);
    const FLinearColor dark(.012f,.022f,.031f,.91f), mint(.27f,.89f,.72f), pale(.93f,.96f,.98f), amber(1,.63f,.16f);
    auto* font=GEngine->GetMediumFont();
    // Evidence labels remain visible when the control HUD is hidden.
    if (g->Take.Partial || !g->Take.SupportSource.IsEmpty()) {
        float x=Canvas->SizeX-326*scale;
        float lines=g->Take.Partial?2.f:1.f;
        DrawRect(dark,x,20*scale,306*scale,(12+26*lines)*scale);
        float y=27*scale;
        if (g->Take.Partial) {
            DrawText(TEXT("PARTIAL    /    DIAGNOSTIC"),amber,x+16*scale,y,font,1.19f*scale,false);
            y+=26*scale;
        }
        FString label=g->Take.SupportSource.IsEmpty()?TEXT("NO SUPPORT PLANE"):TEXT("SUPPORT    /    ")+g->Take.SupportSource.ToUpper();
        DrawText(label,pale,x+16*scale,y,font,1.03f*scale,false);
    }
    if (g->Appearance) {
        float x=Canvas->SizeX-326*scale, y=Canvas->SizeY-57*scale;
        DrawRect(dark,x,y,306*scale,36*scale);
        DrawText(TEXT("OBJ    /    PROXY FIT ONLY"),amber,x+16*scale,y+8*scale,font,1.06f*scale,false);
    }
    if (!g->Hud) return;
    const auto& sample=g->Take.Samples[g->Frame];
    DrawRect(dark,20*scale,20*scale,390*scale,56*scale);
    DrawRect(mint,20*scale,20*scale,3*scale,56*scale);
    const TCHAR* state=g->Paused?TEXT("PAUSED"):Interaction::Status(g->State);
    DrawText(FString::Printf(TEXT("FLOWLAB     /     %s     /     F%04d"),state,g->Frame),pale,36*scale,27*scale,font,scale,false);
    DrawText(FString::Printf(TEXT("HANDS   %s       OWNER   %s       PROP   %s"),
        Interaction::Owner(sample.Hands),Interaction::Owner(sample.Owner), sample.Visible?TEXT("ON"):TEXT("OFF")),
        mint,36*scale,51*scale,font,.83*scale,false);
    FString action=g->IsReplay()?TEXT("Arrows  Step"):TEXT("E  Start / continue     X  Abort");
    DrawRect(dark,20*scale,Canvas->SizeY-57*scale,895*scale,36*scale);
    DrawText(action+TEXT("     Space  Pause     V  View     R  Reset     H  Hide     Esc  Exit"),pale,
        36*scale,Canvas->SizeY-48*scale,font,.9*scale,false);
}
