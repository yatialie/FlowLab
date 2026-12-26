"""Isolate the existing performance. No writes or worktree links under YMHS59."""
import argparse, json, shutil, hashlib, pathlib
p=argparse.ArgumentParser()
p.add_argument('--project',type=pathlib.Path,default=pathlib.Path('C:/一梦衡殇/YMHS59'))
p.add_argument('--init',action='store_true')
args=p.parse_args()
here=pathlib.Path(__file__).resolve().parent
lab=here.parents[4]
source=args.project.resolve(strict=True)
stage=lab/'Results/Object01/UE/MorningStage'
assert not stage.is_symlink() and stage.resolve()==stage and source!=stage
hashes={}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def copy(path):
    src=source/path;dest=stage/path
    hashes[path]=digest(src)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.is_file() or digest(dest)!=hashes[path]:shutil.copyfile(src,dest)
def save(path,txt):
    dest=stage/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.is_file() or dest.read_text('utf8')!=txt:dest.write_text(txt,'utf8',newline='\n')
for folder in ('Content/Morning','Content/Data/Morning','Source/YMHS/Morning'):
    for f in (source/folder).rglob('*'):
        if f.is_file():copy(f.relative_to(source).as_posix())
for name in ('Source/YMHSEditor.Target.cs','Source/YMHS.Target.cs','Source/YMHS/YMHS.cpp','Source/YMHS/YMHS.Build.cs','Config/DefaultInput.ini'):
    copy(name)
config=(source/'Config/DefaultEngine.ini').read_text('utf-8-sig').split('[DerivedDataCacheGraphs]')[0]
config=config.replace('/Game/Lab/L_MotionLab','/Game/Morning/L_MorningTest').replace('YMHS.YMHSLabMode','YMHS.MorningMode')
save('Config/DefaultEngine.ini',config)
project=json.loads((source/'YMHS.uproject').read_text('utf-8-sig'))
project['Plugins']=[v for v in project['Plugins'] if v['Name'] in ('ProceduralMeshComponent','EnhancedInput')]+[dict(Name='AndroidFileServer',Enabled=False)]
save('YMHS.uproject',json.dumps(project,indent=2))
save('original.json',json.dumps(hashes,indent=2,sort_keys=True))
print(stage,len(hashes))
if not args.init:
    exec((here/'instrument_s1.py').read_text('utf8'))
assert all(digest(source/path)==value for path,value in hashes.items())
