#include "CupMode.h"
#include "Modules/ModuleManager.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Components/PoseableMeshComponent.h"
#include "ProceduralMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "UnrealClient.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, CupLab, "CupLab");
namespace Cup {
constexpr auto FileFormat=FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM;
FString XYZ(FVector v){return FString::Printf(TEXT("%.7f,%.7f,%.7f"),v.X,v.Y,v.Z);}
FString XYZW(FQuat q){return FString::Printf(TEXT("%.7f,%.7f,%.7f,%.7f"),q.X,q.Y,q.Z,q.W);}
enum ERun : int {Ready,Picking,Holding,Putting,Done,Replay};
const TCHAR* Status(int state){
    static const TCHAR* names[]={TEXT("READY"),TEXT("LIFT"),TEXT("HOLD"),TEXT("PUT DOWN"),TEXT("REST"),TEXT("REPLAY")};
    return names[state];
}
}
bool ACupKeys::InputKey(const FInputKeyEventArgs& Params){
    if(auto* game=GetWorld()->GetAuthGameMode<ACupMode>();game&&game->bReady){
        const FKey k=Params.Key;
        if(Params.Event==IE_Pressed){
            if(k==EKeys::Escape){FPlatformMisc::RequestExit(false);return true;}
            if(k==EKeys::E||k==EKeys::V||k==EKeys::One||k==EKeys::Two||k==EKeys::T||k==EKeys::R||
               k==EKeys::SpaceBar||k==EKeys::Home||k==EKeys::H||k==EKeys::Left||k==EKeys::Right){
                game->Act(k);return true;
            }
        }
    }
    return Super::InputKey(Params);
}
ACupMode::ACupMode() {
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickGroup=TG_PrePhysics;
    DefaultPawnClass=nullptr;HUDClass=ACupHUD::StaticClass();PlayerControllerClass=ACupKeys::StaticClass();
}
bool ACupMode::Events(){
    TArray<FString> lines;
    if(!FFileHelper::LoadFileToStringArray(lines,*(DataDir/TEXT("motion_events.csv"))))return false;
    for(int k=1;k<lines.Num();k++){
        TArray<FString> fields;lines[k].ParseIntoArray(fields,TEXT(","),false);
        if(fields.Num()<3||!fields[0].IsNumeric())return false;
        const int index=FCString::Atoi(*fields[0]);auto id=fields[2].TrimStartAndEnd().ToLower();
        if(index<0||index>=Motion.Num())return false;
        if(id==TEXT("apex"))Apex=index;
        if(id==TEXT("grip"))GripFrame=index;
        if(id==TEXT("lift"))Lift=index;
        if(id==TEXT("land"))Land=index;
        if(id==TEXT("release"))Release=index;
    }
    return GripFrame>=0&&GripFrame<=Lift&&Lift<=Apex&&Apex<=Land&&Land<=Release&&Release<Motion.Num()&&Motion[Apex].Phase==2;
}
void ACupMode::BootError(const FString& Error){
    UE_LOG(LogTemp,Error,TEXT("S3 %s"),*Error);
    FPlatformMisc::RequestExit(false);
}
void ACupMode::StartPlay(){
    Super::StartPlay();SetActorHiddenInGame(false);
    const auto* cmd=FCommandLine::Get();
    bFilm=FParse::Value(cmd,TEXT("CupProof="),ProofDir);
    bReplay=FParse::Param(cmd,TEXT("S3Replay"));
    bHUD=!FParse::Param(cmd,TEXT("NoCupHUD"));
    FParse::Value(cmd,TEXT("CupView="),View);View=FMath::Clamp(View,0,2);
    FixedLens=FParse::Value(cmd,TEXT("EyeX="),CameraEye.X);
    if(FixedLens){
        const bool ok=FParse::Value(cmd,TEXT("EyeY="),CameraEye.Y)&&FParse::Value(cmd,TEXT("EyeZ="),CameraEye.Z)&&
            FParse::Value(cmd,TEXT("AimX="),CameraAim.X)&&FParse::Value(cmd,TEXT("AimY="),CameraAim.Y)&&
            FParse::Value(cmd,TEXT("AimZ="),CameraAim.Z)&&FParse::Value(cmd,TEXT("LensHF="),CameraFov);
        if(!ok||CameraFov<10||CameraFov>140||!bReplay){BootError(TEXT("Invalid lens"));return;}
    }
    DataDir=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("../../Grip/S3"));
    FParse::Value(cmd,TEXT("CupData="),DataDir);
    auto* cam=GetWorld()->SpawnActor<ACameraActor>();
    Lens=cam->GetCameraComponent();Lens->bConstrainAspectRatio=false;
    auto* pc=GetWorld()->GetFirstPlayerController();
    if(!pc){BootError(TEXT("Missing controller"));return;}
    pc->bAutoManageActiveCameraTarget=false;pc->SetViewTarget(cam);
    Rig=NewObject<UPoseableMeshComponent>(this,TEXT("Performer"));AddInstanceComponent(Rig);
    Rig->SetMobility(EComponentMobility::Movable);Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    auto* skin=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Watch/SK_Contour8.SK_Contour8"));
    if(!skin){BootError(TEXT("Missing Contour8"));return;}
    Rig->SetSkinnedAssetAndUpdate(skin,true);Rig->SetBoundsScale(18);
    Rig->SetCastShadow(true);Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Rig->RegisterComponent();Rig->AddTickPrerequisiteActor(this);
    if(!ReadMotion(DataDir/TEXT("Motion.csv"))){BootError(TEXT("Missing or invalid Motion.csv"));return;}
    if(!bReplay&&!Events()){BootError(TEXT("Interactive mode needs complete ordered recognized grip, lift, apex, land and release events"));return;}
    const TCHAR* files[]={TEXT("Normal.ahp"),TEXT("Small.ahp"),TEXT("Offset.ahp"),TEXT("Both.ahp")};
    for(int i=0;i<4;i++){
        if(!ReadClip(DataDir/files[i],Clip[i])||Clip[i].Frames!=Motion.Num()||Clip[i].Fps!=Clip[0].Fps||Clip[i].Bones!=Clip[0].Bones){
            BootError(FString(TEXT("Invalid or misaligned AHP ")) +files[i]);return;
        }
    }
    Fps=Clip[0].Fps;
    if(FMath::Abs(Fps-30.)>.001){BootError(TEXT("This S3 session requires a 30 Hz clip"));return;}
    Arrange();
    Change((FParse::Param(cmd,TEXT("SmallCup"))?1:0)+(FParse::Param(cmd,TEXT("OffsetCup"))?2:0));
    Frames=bReplay?Motion.Num():TestSchedule(false);
    if(bFilm){
        if(IFileManager::Get().FileExists(*(ProofDir/TEXT("runtime.csv")))){BootError(TEXT("Choose a clean output directory"));return;}
        IFileManager::Get().MakeDirectory(*ProofDir,true);
        UGameViewportClient::OnScreenshotCaptured().AddUObject(this,&ACupMode::Screenshot);
        FString header=TEXT("frame,clock_s,slot,phase,paused,view,key,progress,grip,attached,attach_delta_mm,cx,cy,cz,cqx,cqy,cqz,cqw,wx,wy,wz,wqx,wqy,wqz,wqw,relx,rely,relz,relqx,relqy,relqz,relqw,eye_x,eye_y,eye_z,sensor,valid,depth\n");
        FFileHelper::SaveStringToFile(header,*(ProofDir/TEXT("runtime.csv")),Cup::FileFormat);
        FFileHelper::SaveStringToFile(TEXT("frame,source_frame,mode,take,phase,paused,active,view,key,cup_target_error_mm,angle_error_deg\n"),*(ProofDir/TEXT("control.csv")),Cup::FileFormat);
        FString names;for(auto name:Clip[0].Names)names+=name.ToString()+TEXT("\n");
        FFileHelper::SaveStringToFile(names,*(ProofDir/TEXT("bones.txt")),Cup::FileFormat);
    }
    bReady=true;Show();
    UE_LOG(LogTemp,Display,TEXT("S3 READY mode=%s take=%d frames=%d fps=%.3f"),Cup::Status(State),Take,Frames,Fps);
}
void ACupMode::Change(int32 id){
    Take=FMath::Clamp(id,0,3);Slot=Take&1;
    Base=Take>=2?FVector(3.5,5,0):FVector::ZeroVector;
    Anchor=FTransform(FQuat::Identity,Base);
    JustPicked=false;
    for(int i=0;i<2;i++){Cups[i]->SetVisibility(i==Slot);Cups[i]->SetHiddenInGame(i!=Slot);}
    Clock=0;SourceFrame=0;State=bReplay?Cup::Replay:Cup::Ready;bPaused=false;bAttached=false;
}
void ACupMode::Camera(){
    FVector eye(-61,-12,42),center(-9,10,11);
    double fov=58;
    if(View==1){eye=FVector(-9,-52,24);fov=55;}
    if(View==2){eye=FVector(27,17,37);fov=62;}
    if(FixedLens&&View==0){eye=CameraEye;center=CameraAim;fov=CameraFov;}
    FRotator look=(center-eye).Rotation();look.Yaw+=Yaw;look.Pitch=FMath::Clamp(look.Pitch+Pitch,-83.,83.);
    Lens->GetOwner()->SetActorLocationAndRotation(eye,look);Lens->SetFieldOfView(fov*Zoom);
}
void ACupMode::Show(){
    auto& sample=Motion[SourceFrame];
    Phase=sample.Phase;Alpha=sample.Grip;
    auto& clip=Clip[Take];
    for(int i=0;i<clip.Bones.Num();i++)
        Rig->BoneSpaceTransforms[clip.Bones[i]]=clip.Poses[SourceFrame*clip.Bones.Num()+i];
    FTransform carrier=sample.Delta*Anchor;
    Rig->SetWorldTransform(carrier);
    Rig->MarkRefreshTransformDirty();Rig->RefreshBoneTransforms();
    FTransform wrist=Rig->GetSocketTransform(TEXT("wrist_R"));
    auto* cup=Cups[Slot];
    const bool locked=Phase==2;
    AttachDelta=0;
    if(locked&&!bAttached){
        Relative=carrier.GetRelativeTransform(wrist);
        AttachDelta=FVector::Distance((Relative*wrist).GetLocation(),cup->GetComponentLocation())*10.;
    }
    // Preview reports the solve exactly. Live play uses the single relative grasp while attached.
    cup->SetWorldTransform(locked&&!bReplay?Relative*wrist:carrier);
    bAttached=locked;
    Camera();
}
void ACupMode::Act(const FKey& key){
    Event=key.ToString();
    bool accepted=true;
    if(key==EKeys::H)bHUD=!bHUD;
    else if(key==EKeys::V)View=(View+1)%3;
    else if(key==EKeys::Home){View=0;Yaw=Pitch=0;Zoom=1;}
    else if(key==EKeys::R)Change(Take);
    else if(key==EKeys::SpaceBar)bPaused=!bPaused;
    else if(key==EKeys::Left||key==EKeys::Right){
        if(!bReplay)accepted=false;
        else{
            bPaused=true;
            SourceFrame=FMath::Clamp(SourceFrame+(key==EKeys::Left?-1:1),0,Motion.Num()-1);
            Clock=SourceFrame/Fps;
        }
    }
    else if(key==EKeys::One||key==EKeys::Two||key==EKeys::T){
        if(bReplay||State==Cup::Ready||State==Cup::Done){
            int choice=key==EKeys::T?Take^2:(Take&2)+(key==EKeys::Two?1:0);
            if(bReplay){
                int at=SourceFrame;bool paused=bPaused;
                Change(choice);SourceFrame=at;Clock=at/Fps;bPaused=paused;
            }else Change(choice);
        }else accepted=false;
    }
    else if(key==EKeys::E){
        if(bReplay||bPaused)accepted=false;
        else if(State==Cup::Ready||State==Cup::Done){
            // A new reach starts at the last real landing, also for nonzero XY drift.
            if(State==Cup::Done)Anchor=Motion[0].Delta.Inverse()*Cups[Slot]->GetComponentTransform();
            Clock=0;SourceFrame=0;bAttached=false;JustPicked=true;State=Cup::Picking;
        }
        else if(State==Cup::Holding)State=Cup::Putting;
        else accepted=false;
    }
    if(!accepted)Event+=TEXT("_ignored");
    UE_LOG(LogTemp,Display,TEXT("S3 KEY %s shot=%d source=%d state=%s"),*Event,Shot,SourceFrame,Cup::Status(State));
}
void ACupMode::Next(double dt){
    if(bPaused)return;
    if(JustPicked){JustPicked=false;return;}
    const int last=Motion.Num()-1;
    if(bReplay&&bFilm){SourceFrame=Shot;Clock=Shot/Fps;return;}
    if(State!=Cup::Picking&&State!=Cup::Putting&&State!=Cup::Replay)return;
    Clock+=dt;
    SourceFrame=bFilm?SourceFrame+1:FMath::FloorToInt(Clock*Fps+.00001);
    if(State==Cup::Picking&&SourceFrame>=Apex){
        State=Cup::Holding;SourceFrame=Apex;Clock=Apex/Fps;
    }else if(SourceFrame>=last){
        if(bReplay&&SourceFrame>last){Clock=0;SourceFrame=0;}
        else if(!bReplay){State=Cup::Done;SourceFrame=last;Clock=last/Fps;}
    }
}
void ACupMode::Inject(const FKey& key){
    auto* pc=GetWorld()->GetFirstPlayerController();
    auto* viewport=GetWorld()->GetGameViewport()->Viewport;
    for(bool down:{true,false})pc->InputKey(FInputKeyEventArgs(viewport,FInputDeviceId::CreateFromInternalId(0),key,down?IE_Pressed:IE_Released,down?1.f:0.f,false,FPlatformTime::Cycles64()));
}
int ACupMode::TestSchedule(bool fire){
    // The live interaction never reads this schedule. Automated proof drives the
    // same PlayerController input events as a user, with variable waiting periods.
    auto key=[&](int frame,const FKey& k){if(fire&&Shot==frame)Inject(k);};
    int start=10,end=0;
    for(int round=0;round<3;round++){
        const int freeze=round==0?18:0;
        const int duration=round==0?Motion.Num()+40:round==1?25:50;
        const int hold=start+Apex+freeze;
        const int drop=hold+duration;
        end=drop+Motion.Num()-Apex-2;
        key(start,EKeys::E);
        key(start+4,EKeys::E);
        if(round==0){
            int mid=start+(Lift+Apex)/2;
            key(mid,EKeys::SpaceBar);key(mid+7,EKeys::E);key(mid+freeze,EKeys::SpaceBar);
            key(hold+15,EKeys::V);key(hold+20,EKeys::T);key(hold+25,EKeys::Two);
            key(hold+36,EKeys::SpaceBar);key(hold+40,EKeys::E);key(hold+48,EKeys::SpaceBar);
            key(hold+65,EKeys::V);key(hold+106,EKeys::V);
        }
        key(drop,EKeys::E);key(drop+5,EKeys::E);
        if(round==1){key(end+8,EKeys::Two);key(end+14,EKeys::T);}
        start=end+24;
    }
    key(end+11,EKeys::R);key(end+15,EKeys::One);key(end+20,EKeys::T);
    return end+32;
}
void ACupMode::Script(){
    if(!bReplay)TestSchedule(true);
}
void ACupMode::ControlRecord(){
    const FTransform m=Motion[SourceFrame].Delta*Anchor;auto tr=Cups[Slot]->GetComponentTransform();
    FString row=FString::Printf(TEXT("%d,%d,%s,%d,%d,%d,%d,%d,%s,%.7f,%.7f\n"),Shot,SourceFrame,Cup::Status(State),Take,Phase,int(bPaused),int(bAttached),View,*Event,
        (tr.GetLocation()-m.GetLocation()).Size()*10.,
        FMath::RadiansToDegrees(tr.GetRotation().AngularDistance(m.GetRotation())));
    bool saved=FFileHelper::SaveStringToFile(row,*(ProofDir/TEXT("control.csv")),Cup::FileFormat,&IFileManager::Get(),FILEWRITE_Append);
    check(saved);
}
void ACupMode::Tick(float dt){
    Super::Tick(dt);if(!bReady||bDone)return;
    auto* pc=GetWorld()->GetFirstPlayerController();if(!pc)return;
    if(bFilm){
        if(Shot>=0&&Shot!=Written){FScreenshotRequest::RequestScreenshot(false);return;}
        if(++Shot>=Frames){
            bDone=true;
            FFileHelper::SaveArrayToFile(Proof,*(ProofDir/TEXT("UE-pose.bin")));
            UE_LOG(LogTemp,Display,TEXT("S3 DONE frames=%d"),Frames);FPlatformMisc::RequestExit(false);return;
        }
        if(Shot<0)return;
        Event=TEXT("-");Script();Next(1./Fps);
    }else{
        if(pc->IsInputKeyDown(EKeys::RightMouseButton)){
            float dx=0,dy=0;pc->GetInputMouseDelta(dx,dy);
            Yaw=FMath::Clamp(Yaw+.12*dx,-48.,48.);Pitch=FMath::Clamp(Pitch+.12*dy,-36.,36.);
        }
        Next(FMath::Min(double(dt),.1));
    }
    Show();
    if(bFilm){Record();ControlRecord();FScreenshotRequest::RequestScreenshot(false);}
}
void ACupHUD::DrawHUD(){
    Super::DrawHUD();
    auto* m=GetWorld()->GetAuthGameMode<ACupMode>();
    if(!m||!m->bReady||!Canvas||!m->bHUD)return;
    const float w=Canvas->SizeX,h=Canvas->SizeY,s=FMath::Max(.65f,w/1520.f);
    const FLinearColor aqua(.34f,.91f,.78f),pale(.93f,.95f,.98f),bg(.008f,.017f,.023f,.92f);
    auto label=[&](const FString& t,float x,float y,float size,FLinearColor c){DrawText(t,c,x,y,GEngine->GetMediumFont(),size*s,false);};
    const TCHAR* view[]={TEXT("POV"),TEXT("SIDE"),TEXT("REVERSE")};
    FString state=m->bPaused?TEXT("PAUSED"):Cup::Status(m->State);
    DrawRect(bg,20*s,20*s,372*s,54*s);DrawRect(aqua,20*s,20*s,3*s,54*s);
    label(FString::Printf(TEXT("FLOWLAB    /    S3    /    %s    /    F%03d"),*state,m->SourceFrame),36*s,26*s,.95f,pale);
    label(FString::Printf(TEXT("%s      %s      %s"),view[m->View],m->Slot?TEXT("80%"):TEXT("100%"),m->Take>1?TEXT("OFFSET"):TEXT("CENTER")),36*s,49*s,.85f,aqua);
    FString key=m->bReplay?TEXT("SPACE  Pause     Arrows  Step"):m->State==Cup::Holding?TEXT("E  Put down"):m->State==Cup::Ready||m->State==Cup::Done?TEXT("E  Pick up"):TEXT("Action in progress");
    DrawRect(bg,20*s,h-63*s,850*s,40*s);
    label(key+TEXT("       V  Camera     1 / 2  Size     T  Position     R  Reset     H  Hide     ESC  Exit"),36*s,h-52*s,.86f,pale);
}
