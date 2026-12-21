from pathlib import Path
import shutil,hashlib,sys,os,json,csv,zipfile
L=Path(__file__).resolve().parents[1]
O=Path(sys.argv[1]);W=L/'Proof/Output'
assert O.name=='NightShift-04' and (W/'Checks/Video.json').exists()
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for buf in iter(lambda:f.read(1<<20),b''):h.update(buf)
 return h.hexdigest()
def copy(p,q):
 q.parent.mkdir(parents=True,exist_ok=True)
 tmp=q.with_name(q.name+'.new')
 with tmp.open('wb') as output,p.open('rb') as inp:
  shutil.copyfileobj(inp,output)
  output.flush();os.fsync(output.fileno())
 assert digest(tmp)==digest(p)
 tmp.replace(q)
 assert digest(q)==digest(p)
for a in W.rglob('*'):
 if a.is_file():copy(a,O/a.relative_to(W))
items={'Source-frames.csv':'Build/timing.csv','FAH-hands.jsonl':'Source/FAH-raw.jsonl','Grip-timing.npz':'Build/events.npz','Blender-contacts.csv':'Review/Leaf-blender.csv','UE-bones.csv':'NightShift/Saved/Proof/Player/Bones.csv','UE-bone-delta.csv':'Review/Leaf-Player-bones.csv','UE-finger-nearest.csv':'Review/runtime_Leaf-touch.csv','UE-issues.csv':'Review/runtime_Leaf-issues.csv','UE-recheck.txt':'Logs/checkUE10.log','Blender-recheck.txt':'Logs/rig10.log','Playback.txt':'Logs/verification.log','Source.txt':'Source/Credit.txt'}
for dest,src in items.items():copy(L/src,O/'Checks'/dest)
for n,filename in [('LiveTrial','Input-test.txt'),('LeafFinal','Game-log.txt'),('DeliveryLow','Low-log.txt')]:
 rows=(L/'Logs'/(n+'.log')).read_text(encoding='utf8',errors='replace').splitlines()
 clean=[r for r in rows if any(t in r for t in ['LogTemp: Display: PROOF','WATCH:','LogLoad: LoadMap: /Game/Watch/L_Pickup','LogExit: Exiting.','Engine exit requested (reason: Win RequestExit)','LogWorld: Bringing World /Game/Watch/L_Pickup'])]
 assert any('WATCH: ready' in r for r in clean)
 if n=='LiveTrial':assert sum('WATCH: stopped' in r for r in clean)==5
 else:assert any('PROOF 179' in r for r in clean)
 (O/'Checks'/filename).write_text('\n'.join(clean),encoding='utf8')
with zipfile.ZipFile(O/'Pickup-UE59.zip') as z:
 assert z.testzip() is None
 for n in z.namelist():
  if '/Content/' in n or '/Source/' in n:
   assert hashlib.sha256(z.read(n)).hexdigest()==digest(O/n),n
 files=len(z.namelist())
print('package records',files)
print('source frames',len((O/'Checks/FAH-hands.jsonl').read_text().splitlines()))
assert len((O/'Checks/Source-frames.csv').read_text().splitlines())==181
assert (O/'Pickup.blend').stat().st_size>5000000
for n in ['Pickup-Compare.mp4','Pickup-Review.mp4','Pickup-UE-4K.mp4','Pickup-Low.mp4','Pickup-Process.mp4','Pickup.blend','Pickup-UE59.zip']:
 print(n,(O/n).stat().st_size,digest(O/n)[:12])