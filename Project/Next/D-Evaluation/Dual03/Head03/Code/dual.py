"""Head03 common paths, hash and UE helpers. Never write to an earlier version."""
from pathlib import Path
import sys,json,hashlib,subprocess as sp,os,time,datetime as dt,re,struct,shutil
import numpy as np,cv2
from scipy.spatial.transform import Rotation as Rot
S=Path(__file__).resolve().parent
ROOT=S.parents[5]
L=ROOT/'Hands/LensLab_Head03';PREV=L.parent/'LensLab_Head02'
OLD=L.parent/'LensLab';TOOLS=L.parent/'AutoHands8/Tools'
D=ROOT/'Deliveries/NightShift-Head03'
J=L/'Jobs';B=L/'Render';Q=L/'QA';I=L/'Inputs';T=L/'Tracks';E=D/'Checks';C=D/'Clips'
M=('Rifle','Pistol');SCENES=('Rifle','Pistol','Free')
UE=Path('C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')
PROJ=L/'Stage/NightShift.uproject'
DLL=PROJ.parent/'Binaries/Win64/UnrealEditor-NightShift.dll'
HFOV=110
FLAGS=getattr(sp,'CREATE_NO_WINDOW',0)
cv2.setNumThreads(3)
def kf(w=3840):return .5*w/np.tan(np.deg2rad(HFOV*.5))
def utc():return dt.datetime.now(dt.timezone.utc).isoformat()
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(4194304),b''):h.update(b)
 return h.hexdigest()
def probe(p):
 return json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames,avg_frame_rate,codec_name,duration','-of','json',str(p)],creationflags=FLAGS))['streams'][0]
def run(args,wd=L,log=None,timeout=900):
 args=list(map(str,args));opts=dict(check=True,cwd=wd,creationflags=FLAGS,timeout=timeout,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'})
 if log:
  with log.open('a',encoding='utf8') as file:
   sp.run(args,stdout=file,stderr=sp.STDOUT,**opts)
 else:sp.run(args,**opts)
def stream_header(track):
 with track.open('rb') as f:
  v,n,count,item,fps=struct.unpack('<iiiif',f.read(20));assert v==1024 and fps==60
  names=[f.read(32).split(b'\0')[0].decode() for _ in range(count)]
 return n,names
def readback(p,names):
 d=np.fromfile(p,dtype=[('frame','<i4'),('poses','<f4',(len(names),7))])
 assert np.array_equal(d['frame'],np.arange(len(d))) and np.isfinite(d['poses']).all()
 return d['poses'].astype(float)
def readcam(p):
 d=np.fromfile(p,dtype=[('i','<i4'),('v','<f8',(4,3))])
 assert np.array_equal(d['i'],np.arange(len(d))) and np.isfinite(d['v']).all()
 R=d['v'][:,1:].transpose(0,2,1)
 assert np.max(abs(np.linalg.det(R)-1))<1.e-6
 return R,d['v'][:,0]
def capture(name,track,scene,mode,width=3840,item=True,angle=74,wide=False,depth=False,rig=True):
 n,names=stream_header(track)
 hh=width*9//16 if wide else width*3//4
 log=L/'Logs'/(name+'.ue.log');out=B/name
 # In replay only: retain frames in which both predicted hands are off screen.
 # A plain UE backdrop keeps the old blank-viewport startup guard from skipping these frames.
 if scene is None and not item:
  rig=False
  scene=I/(name+'.scene')
  scene.write_text('1 3560550 0 -122 0 0 0 0 1 630 4 460 0\n'+'pose 0 0 0 0 0 0 0 1\n'*n)
 cfg=dict(build=sha(DLL),scene=sha(scene) if scene else None,track=sha(track),mode=mode,width=width,item=item,height=hh,depth=depth,rig=rig,frames=n,map=sha(PROJ.parent/'Content/Watch/L_Ego.umap'),fov=angle)
 receipt=out/'verified.json'
 if receipt.exists():
  z=load(receipt);assert z['cfg']==cfg and z['poses']==sha(out/'poses.bin') and z['views']==sha(out/'views.bin')
  assert len(list(out.glob('*.jpg')))==n
  return out
 args=[UE,PROJ,'-game','-NativeArms','-Matte',f'-LensTrack={track}',f'-HFOV={angle}',f'-ViewModeId={mode}','-ForceRes',f'-ResX={width}',f'-ResY={hh}','-windowed','-NoSplash','-NoScreenMessages','-nosound','-NoLiveCoding','-NoTextureStreaming','-NoErrorReport','-nop4','-ModelContextProtocolPort=9338','-ReviewFrames',f'-ReviewRoot={B}',f'-ReviewGroup={name}','-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK','-FPS=60','-BENCHMARKSECONDS=200','-RenderOffscreen','-unattended',f'-abslog={log}','-ExecCmds=r.AntiAliasingMethod 1,r.AmbientOcclusionLevels 0,r.BloomQuality 0']
 if depth:args.extend(['-SaveDepth','-TiltDown'])
 if not wide:args.append('-FourThree')
 if scene:args.extend((['-HeadRig'] if rig else [])+[f'-PlainScene={scene}'])
 if not item:args.append('-NoItem')
 print('CAPTURE',name,n,utc(),flush=True)
 run(args,UE.parent)
 facts=[x.split('LogTemp:')[-1]for x in log.read_text(encoding='utf8',errors='ignore').splitlines() if any(k in x for k in ['HEAD03 CAMERA','HEAD03 units','PROOF frame','HANDS: saved','RELOAD SOURCE'])]
 assert len(readback(out/'poses.bin',names))==n==len(readcam(out/'views.bin')[0])
 assert sorted(p.name for p in out.glob('*.jpg'))==['%06d.jpg'%i for i in range(n)]
 assert cv2.imread(str(out/'000000.jpg')).shape==(hh,width,3)
 save(receipt,dict(cfg=cfg,poses=sha(out/'poses.bin'),views=sha(out/'views.bin'),facts=facts,time=utc()))
 print('GAME',name,facts[:3],utc(),flush=True)
 return out
def encode(folder,out,n,hevc=False):
 receipt=out.with_suffix('.json');cfg=sha(folder/'verified.json')
 if receipt.exists():
  q=load(receipt);assert q['sha']==sha(out) and q['input']==cfg
 else:
  temp=out.with_suffix('.part.mp4')
  run(['ffmpeg','-y','-v','error','-threads','3','-framerate','60','-start_number','0','-i',folder/'%06d.jpg','-map','0:v','-vf','setsar=1','-frames:v',n,'-c:v','libx265' if hevc else 'libx264','-crf','13','-threads','6','-preset','veryfast','-an','-g','30','-pix_fmt','yuv420p','-movflags','+faststart',temp])
  temp.replace(out)
  save(receipt,dict(sha=sha(out),input=cfg,frames=n))
 m=probe(out);assert (m['width'],m['height'],int(m['nb_frames']),m['avg_frame_rate'])in [(1920,1440,n,'60/1'),(2560,1440,n,'60/1')]

