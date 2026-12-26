"""Stage a second standalone game. Share only geometry, the clip reader and telemetry, never a source take."""
from pathlib import Path
import shutil,hashlib,sys
here=Path(__file__).resolve().parents[1]
root=here.parents[3]
dock='--dock' in sys.argv
room='--room' in sys.argv or dock
out=root/'Results/Object01/UE'/('S3Player3' if dock else 'S3Player2' if room else 'S3Player')
assert out.resolve()==out and out.name in ('S3Player','S3Player2','S3Player3')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sync(rel,src=None):
    dest=out/rel
    src=src or here/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists() or sha(src)!=sha(dest):shutil.copy2(src,dest)
def save(rel,text):
    dest=out/rel
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists() or dest.read_text('utf8')!=text:dest.write_text(text,'utf8')
for rel in ('Config/DefaultInput.ini','Config/DefaultEngine.ini','Source/CupLab.Target.cs',
            'Source/CupLabEditor.Target.cs','Source/CupLab/CupLab.Build.cs','CupLab.uproject',
            'Source/CupLab/CupScene.cpp','Source/CupLab/CupProof.cpp'):
    sync(rel)
for f in ('M_Cuff04','M_Measure','M_Nail04','M_Skin04','SK_Contour8','SK_Contour8_Skeleton'):
    rel='Content/Watch/'+f+'.uasset'
    sync(rel,root/'Hands/AutoHands8/NightShift'/rel)
# Exclude all prior animation timing, lookup tables and command handling.
base=(here/'Source/CupLab/CupMode.cpp').read_text('utf8')
reader=base[base.index('bool ACupMode::ReadClip'):base.index('void ACupMode::StartPlay')]
assert 'Cup::End' not in reader and 'Script' not in reader and 'Clock' not in reader
save('Source/CupLab/CupReader.cpp','#include "CupMode.h"\n#include "Components/PoseableMeshComponent.h"\n#include "Misc/FileHelper.h"\n#include "Serialization/MemoryReader.h"\n'+reader)
for ext in ('h','cpp'):sync('Source/CupLab/CupMode.'+ext,here/('S3/CupMode.'+ext))
if room:
    # All changes are scoped to spectator framing and background, outside the action.
    p='Source/CupLab/CupScene.cpp'
    source=(here/p).read_text('utf8')
    wall='    // Fluted soap tray, bar, amber pump bottle and ceramic canister.'
    assert source.count(wall)==1
    save(p,source.replace(wall,'''    s.Color(0x8B9990).Box(V(-35,0,-48), V(192,196,1));
    s.Color(0x839F97).Box(V(-87,0,37), V(2,190,210));
    s.Color(0x526E66).Box(V(-85,0,-5), V(3,186,83));
    for(int i=-3;i<=3;i++){
        s.Color(0x44655E).Box(V(-83,26.*i,0), V(1.2,.56,73));
        s.Color(0xBF9958).Box(V(-82,26.*i+13,29), V(1.5,6.,.85));
    }
    s.Color(0xCAB99B).Box(V(-81,0,37), V(12,185,2));
    for(int i:{-1,1})s.Color(0x67847D).Box(V(-74,74.*i,38), V(40,4,205));
    s.Color(0x6C8F82).Box(V(3,0,-22), V(77,206,39));
    '''+wall))
    p='Source/CupLab/CupMode.cpp'
    code=(here/'S3/CupMode.cpp').read_text('utf8')
    code=code.replace('FVector(-9,-52,24);fov=55;', 'FVector(-13,-57,34);center=FVector(-6,4,13);fov=60;')
    code=code.replace('FVector(27,17,37);fov=62;', 'FVector(27,21,47);center=FVector(-7,6,13);fov=65;')
    if dock:
        sync('Source/CupLab/Return.h',here/'S3/Return.h')
        code='#include "CupMode.h"\n#include "Return.h"\n'+code
        marker='    FTransform carrier=sample.Delta*Anchor;'
        assert code.count(marker)==1
        code=code.replace(marker,marker+'''
    if(!bReplay){
        auto solve=Cup::AtHome(Motion,Base,Anchor,SourceFrame,Apex,Land,Release);
        carrier.AddToTranslation(solve.Translation);
        if(bFilm&&Shot>=0)solve.Save(ProofDir,Shot,SourceFrame);
    }''')
    save(p,code)
print(out)

