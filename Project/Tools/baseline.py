"""Local verification and frozen source reference for FlowLab. Normal runs do not edit any files."""
from pathlib import Path
import json,hashlib,sys,zipfile,datetime as dt
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'Project/Baseline'
V=ROOT/'Hands/AutoHands8'
L=ROOT/'Hands/LensLab'
D=ROOT/'Deliveries'
SNAP=BASE/'AutoHands82-source.zip'
INDEX=BASE/'v82.json'
def read(path):
 return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def expect(path,h):
 if sha(path)!=h:raise ValueError('Baseline differs: '+str(path))
def check_original():
 a=read(V/'Check/locked8.json')['files']
 b=read(L/'QA/plan.json')['spec']
 for rel,value in a.items():expect(V/rel,value)
 for k,value in b['modules'].items():expect(V/'Tools'/(k+'.py'),value)
 for k,value in b['assetHashes'].items():expect(L/'Reference'/(k+'.src'),value)
 expect(V/'Models/bind12239.npz',b['model'])
 root=D/'NightShift-FOV'
 cfg=read(root/'Checks/Release.json')
 expect(L/'QA/plan.json',cfg['locked'])
 if cfg['totalFrames']!=1008 or cfg['mainHandRows']!=1512:raise ValueError('LensLab receipt')
 n=0
 for case in (root/'Cases').iterdir():
  if not (case/'receipt.json').exists():continue
  k=case.name;rec=read(case/'receipt.json')
  expect(root/f'Original/{k}.mp4',rec['input']);expect(case/(k+'.ahp'),rec['result'])
  expect(L/'Jobs'/k/'Near/delivery.npz',rec['rig'])
  expect(case/'UE-pose.bin',read(case/'verified.json')['readback'])
  expect(case/'template.bin',read(case/'native.json')['poses'])
  expect(case/'rebound.bin',read(case/'rebound.json')['file'])
  expect(L/'QA'/(k+'-same.src'),read(case/'rebound.json')['input'])
  n+=1
 if n!=8:raise ValueError('Expected six angles and two controls')
 o=D/'NightShift-Outlast'
 m=read(o/'Checks/Release.json')['motion']
 for path,key in [(V/'Data/Courtyard.mp4','rgb'),(V/'Full/Courtyard/Near/delivery.npz','poses'),(o/'Cases/Foreground/Courtyard.ahp','stream'),(o/'Cases/Foreground/Hands.npz','hands')]:expect(path,m[key])
 c=read(V/'Check/campaign-release.json')
 expect(V/'Data/Campaign.mp4',c['input']);expect(V/'Full/Campaign/Screened/delivery.npz',c['motion'])
 expect(D/'NightShift-08/Cases/Campaign/Campaign.ahp',c['clip'])
 print('PASS locked core %d, Near modules %d, LensLab %d cases, Outlast, Campaign'%(len(a),len(b['modules']),n))
def freeze():
 if SNAP.exists()or INDEX.exists():raise FileExistsError('Reference exists. Keep this checkpoint and create new experiments separately.')
 a=read(V/'Check/locked8.json')['files']
 mod=set(read(L/'QA/plan.json')['spec']['modules'])|{Path(x).stem for x in a if x.startswith('Tools/')}
 mod.update('pipeline motion_review8 viewer viewport skin_measure surface_report8 passes shadow badges'.split())
 source=['Tools/'+m+'.py' for m in sorted(mod)]+['Tools/review.html','Tools/clearance.cpp','Tools/skincheck.cpp','RunNear.cmd','OpenFBX.cmd','Tools/reopen.py','Build/clearance.ps1','Build/compile.ps1']
 runtime=[p for p in a if p.startswith(('Assets/','Models/','Build/'))]
 for path in ('Models','Assets'):
  runtime.extend(i.relative_to(V).as_posix() for i in (V/path).iterdir() if i.is_file() and i.name in ('align.npz','bones.json','anatomic.npy','surface.json','nails.npz','elastic.npy','optimized.npy'))
 player=[p.relative_to(V).as_posix()for p in (V/'Player/Windows').rglob('*')if p.is_file()and not {'Takes','Saved'}.intersection(p.parts)and not p.name.startswith('Manifest_')]
 bench=[x for x in (L/'Scripts').iterdir()if x.is_file()and x.suffix in ('.html','.py','.cjs','.ps1')]
 bench.extend(x for x in (L/'Stage/Source').rglob('*')if x.is_file() and x.suffix in ('.cpp','.h','.cs'))
 bench.extend([L/'Stage/NightShift.uproject',L/'QA/plan.json'])
 bench.extend([V/'Tools/studio.py',V/'AutoHands.cmd',V/'RunCLI.cmd'])
 bench.extend(x for x in (V/'NightShift/Source').rglob('*')if x.is_file()and x.suffix in ('.cpp','.h','.cs'))
 ref=sorted(set([V/p for p in source]+bench))
 with zipfile.ZipFile(SNAP,'x',zipfile.ZIP_DEFLATED,compresslevel=6)as out:
  for f in ref:out.write(f,f.relative_to(ROOT).as_posix())
 with zipfile.ZipFile(SNAP)as z:
  if z.testzip():raise ValueError('Bad snapshot')
  for f in ref:
   if hashlib.sha256(z.read(f.relative_to(ROOT).as_posix())).hexdigest()!=sha(f):raise ValueError(str(f))
 manifest=dict(date=dt.datetime.now().astimezone().isoformat(),version='8.2 Near preview',snapshot=sha(SNAP),source=sorted(source),dependencies=sorted(set(runtime)),player=sorted(player),files={f.relative_to(ROOT).as_posix():sha(f)for f in sorted(set(ref+[V/p for p in runtime+player]))})
 with INDEX.open('x',encoding='utf8')as out:json.dump(manifest,out,indent=2,ensure_ascii=False)
def check():
 m=read(INDEX);expect(SNAP,m['snapshot'])
 for p,v in m['files'].items():expect(ROOT/p,v)
 print('PASS snapshot and local dependencies',len(m['files']))
if __name__=='__main__':
 check_original()
 if sys.argv[1:]==['--freeze']:freeze()
 check()
