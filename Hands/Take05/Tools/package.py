"""Publish verified media, retaining the preview if a user changed anything in it."""
from pathlib import Path
import shutil,hashlib,json,zipfile,sys,os,csv
L=Path(__file__).resolve().parents[1];D=L/'Build'
O=Path(sys.argv[1]).resolve()
W=L/'Proof'/'Revised'
T=W/'Checks'
assert O.name=='NightShift-05' and T.is_dir() and (T/'Video.json').exists()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for buf in iter(lambda:f.read(1<<20),b''):h.update(buf)
 return h.hexdigest()
def copy(p,q):
 q.parent.mkdir(parents=True,exist_ok=True)
 if q.exists() and sha(q)==sha(p):return
 tmp=q.with_name(q.name+'.sync')
 with tmp.open('wb') as y,p.open('rb') as x:
  shutil.copyfileobj(x,y)
  y.flush();os.fsync(y.fileno())
 assert sha(p)==sha(tmp)
 tmp.replace(q)
 assert sha(p)==sha(q)
def logpart(n,tag):
 lines=(L/'Logs'/(n+'.log')).read_text(encoding='utf8',errors='replace').splitlines()
 assert not any('Failed to compile Material' in r or 'missing usage flag' in r or ': Error:' in r for r in lines)
 useful=[r for r in lines if any(t in r for t in ['LogTemp: Display: PROOF ','WATCH:','LogLoad: LoadMap: /Game/Watch/L_Letter','LogExit: Exiting.','LogWorld: Bringing World /Game/Watch/L_Letter'])]
 assert any('WATCH: ready' in r for r in useful) and any('LogExit: Exiting.' in r for r in useful)
 if n=='CedarTrial':assert sum('WATCH: stopped' in r for r in useful)==5
 else:assert any('PROOF 179' in r for r in useful)
 (T/tag).write_text('\n'.join(useful),encoding='utf8')
for name,tag in [('CedarTrial','Input-test.txt'),('Cedar4K','Game-log.txt'),('CedarLow','Low-log.txt')]:logpart(name,tag)
info={'Grips.csv':'Review/runtime_Cedar-holds.csv','Blender-surfaces.csv':'Review/Cedar-blender.csv','UE-fingers.csv':'Review/runtime_Cedar-touch.csv','UE-bones.csv':'NightShift/Saved/Proof/Player/Bones.csv','UE-bone-delta.csv':'Review/Cedar-Player-bones.csv','UE-issues.csv':'Review/runtime_Cedar-issues.csv','UE-recheck.txt':'Logs/cedarMesh.log','Blender-open.txt':'Logs/InspectCedar.log','Blender-recheck.txt':'Logs/rigCedar.log','Tracking.jsonl':'Source/FAH-raw.jsonl','Source.txt':'Source/6787193.txt','Source-frames.csv':'Build/timing.csv','Playback.txt':'Logs/verifyCedar.log'}
for dst,src in info.items():copy(L/src,T/dst)
assert 'ALL OK' in (T/'Playback.txt').read_text()
assert 'BLEND OK' in (T/'Blender-open.txt').read_text()
with zipfile.ZipFile(W/'Letter-UE59.zip') as z:
 assert z.testzip() is None and len(z.namelist())==61
 for n in z.namelist():
  assert n.startswith('NightShift/') and '..' not in Path(n).parts and hashlib.sha256(z.read(n)).hexdigest()==sha(W/n)
 members=z.namelist()
prev=O/'Letter-UE59.zip';backup=L/'Proof'/'Previous'
if prev.exists() and sha(prev)!=sha(W/prev.name):
 with zipfile.ZipFile(prev) as old:
  for n in old.namelist():
   if n.startswith('NightShift/Content/') and (O/n).is_file():
    assert sha(O/n)==hashlib.sha256(old.read(n)).hexdigest(),('preserve',n)
  for n in old.namelist():
   if n not in members and n.startswith('NightShift/Content/Watch/') and Path(n).stem in {'AN_Archive','SK_Archive','SK_Archive_Skeleton'} and (O/n).is_file():
    (backup/n).parent.mkdir(exist_ok=True,parents=True)
    (O/n).replace(backup/n)
 copy(prev,backup/prev.name)
for n in members:
 if n.startswith('NightShift/Config/') and (O/n).exists():
  if sha(O/n)!=sha(W/n): copy(O/n,backup/n)
 copy(W/n,O/n)
for p in list(W.glob('*.mp4'))+list(W.glob('*.blend'))+list(W.glob('*.zip'))+list(T.iterdir()):
 if not p.is_file():continue
 copy(p,O/p.relative_to(W))
final=list(O.glob('*.mp4'))+list(O.glob('*.blend'))+list(O.glob('*.zip'))
with (O/'Checks/Manifest.txt').open('w',encoding='utf8') as h:
 for p in final:
  print(p.name,p.stat().st_size)
  h.write(sha(p)+'  '+p.name+'\n')
print('PROJECT OK',len(members))