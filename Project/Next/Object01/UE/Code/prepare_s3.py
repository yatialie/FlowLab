"""Make an isolated copy of the pre-existing R1 app, altering only lens and measurement hooks."""
from pathlib import Path
import hashlib,json,shutil
here=Path(__file__).resolve().parents[1]
lab=here.parents[3]
base=lab/'Results/Object01/UE'
prior=base/'Stage'
out=base/'S3Stage'
reference=base/'S3Source/Reference'
snapshot=reference/'Origin'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert out.resolve()==out and reference.resolve()==reference
manifest={}
files=[p.relative_to(here) for name in ['Config','Source'] for p in (here/name).rglob('*') if p.is_file() and p.name!='S1Probe.h']
files.append(Path('CupLab.uproject'))
for fn in files:
    old=prior/fn
    assert old.is_file() and sha(old)==sha(here/fn),fn
    manifest[fn.as_posix()]=sha(old)
    for dest in (snapshot/fn,out/fn):
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():shutil.copy2(old,dest)
        if dest.is_relative_to(snapshot):assert sha(dest)==sha(old)
for src in [*list((prior/'Content/Watch').glob('*.uasset')),base.parent/'Grip/R01/Normal.ahp',base.parent/'Grip/R01/Small.ahp']:
    rel=Path('Content/Watch')/src.name if src.suffix=='.uasset' else Path('InputClips')/src.name
    dest=out/rel;dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copy2(src,dest)
    assert sha(dest)==sha(src)
    manifest[rel.as_posix()]=sha(src)
for p in (base/'R1-Normal/UE-pose.bin',base/'R1-Normal/runtime.csv',lab/'Deliveries/FlowLab-Object01/Play.cmd',prior/'Binaries/Win64/UnrealEditor-CupLab.dll'):
    manifest[str(p.relative_to(lab))]=sha(p)
f=snapshot/'sha256.json'
if f.exists():assert json.loads(f.read_text('utf8'))==manifest
else:f.write_text(json.dumps(manifest,indent=2),'utf8')
def patch(fn,a,b):
    p=Path('Source/CupLab')/fn
    body=(snapshot/p).read_text('utf8')
    assert body.count(a)==1
    new=body.replace(a,b)
    if (out/p).read_text('utf8')!=new:(out/p).write_text(new,'utf8')
patch('CupMode.cpp','    auto r=(center-eye).Rotation();',r'''    // Fixed calibration lens overrides the game's view selection, never the authored movement.
    const auto* args=FCommandLine::Get();
    if(FParse::Param(args,TEXT("S3Camera"))){
        check(!bReplay);
        const bool configured=FParse::Value(args,TEXT("EyeX="),eye.X)&&FParse::Value(args,TEXT("EyeY="),eye.Y)&&FParse::Value(args,TEXT("EyeZ="),eye.Z)&&
            FParse::Value(args,TEXT("AimX="),center.X)&&FParse::Value(args,TEXT("AimY="),center.Y)&&FParse::Value(args,TEXT("AimZ="),center.Z)&&FParse::Value(args,TEXT("LensHF="),fov);
        check(configured);
    }
    auto r=(center-eye).Rotation();''')
patch('CupProof.cpp','    Written=Shot;',r'''    FSceneViewProjectionData calibration;
    auto* local=pc->GetLocalPlayer();
    if(!local||!local->GetProjectionData(pc->GetWorld()->GetGameViewport()->Viewport,calibration)){
        UE_LOG(LogTemp,Error,TEXT("Projection readback failed"));FPlatformMisc::RequestExit(false);return;
    }
    auto rect=calibration.GetConstrainedViewRect();
    FString m=FString::Printf(TEXT("%d,%d,%d,%d,%d,"),Shot,rect.Min.X,rect.Min.Y,rect.Max.X,rect.Max.Y);
    m+=Cup::XYZ(calibration.ViewOrigin);
    for(auto mat:{calibration.ProjectionMatrix,calibration.ViewRotationMatrix,calibration.ComputeViewProjectionMatrix()})
        for(int i=0;i<4;i++)for(int j=0;j<4;j++)m+=FString::Printf(TEXT(",%.12f"),double(mat.M[i][j]));
    FFileHelper::SaveStringToFile(m+TEXT("\n"),*(ProofDir/TEXT("projection.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
    const FQuat measured=mc.Rotation.Quaternion();
    FString fixed=FString::FromInt(Shot)+TEXT(",")+Cup::XYZ(mc.Location)+TEXT(",")+Cup::XYZW(measured)+FString::Printf(TEXT(",%.7f\n"),double(mc.FOV));
    FFileHelper::SaveStringToFile(fixed,*(ProofDir/TEXT("measured.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
    Written=Shot;''')
p=out/'Source/CupLab/CupProof.cpp'
p.write_text(p.read_text('utf8').replace('#include "CupMode.h"','#include "CupMode.h"\n#include "Engine/LocalPlayer.h"\n#include "SceneView.h"\n#include "Engine/GameViewportClient.h"'),'utf8')
print(out)

