"""Dual02: isolated fixed-stage UE game runs. Primary footage comes from the verified 110-degree tests."""
from pathlib import Path
import sys,json,hashlib,subprocess as sp,os,time,datetime as dt,re,struct,shutil
import numpy as np,cv2
from scipy.spatial.transform import Rotation as Rot
L=Path(__file__).resolve().parents[1]
ROOT=L.parents[1]
OLD=L.parent/'LensLab';BASE=ROOT/'Deliveries/NightShift-FOV';TOOLS=L.parent/'AutoHands8/Tools'
V=int(os.getenv("VIEW","0"))
assert V in range(3)
keyV="B"+str(V)
POS=([50,0,100],[-50,0,100],[0,-50,100])[V]
D=ROOT/'Deliveries/NightShift-Dual02'/keyV
J=L/'Jobs'/keyV;B=L/'Render'/keyV;Q=L/'QA'/keyV;S=L/'Scripts';I=L/'Inputs'/keyV;T=L/'Tracks'/keyV;E=D/'Checks';C=D/'Clips'
for path in (J,B,Q,I,T,E,C,D/'Cases',D/'Original'):path.mkdir(parents=True,exist_ok=True)
for file in ['lengths.json','neutral.json']:
 if not (Q/file).exists():shutil.copy2(L/'QA'/file,Q/file)
 assert (Q/file).read_bytes()==(L/'QA'/file).read_bytes()
M=('Rifle','Pistol');UE=Path('C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')
PROJ=L/'Stage/NightShift.uproject'
DLL=PROJ.parent/'Binaries/Win64/UnrealEditor-NightShift.dll'
FLAGS=getattr(sp,'CREATE_NO_WINDOW',0)
HFOV=110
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
 args=list(map(str,args))
 if log:
  with log.open('a',encoding='utf8') as file:
   sp.run(args,check=True,cwd=wd,stdout=file,stderr=sp.STDOUT,creationflags=FLAGS,timeout=timeout,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'})
 else:sp.run(args,check=True,cwd=wd,creationflags=FLAGS,timeout=timeout)
def stream_header(track):
 with track.open('rb') as f:
  v,n,count,item,fps=struct.unpack('<iiiif',f.read(20));assert v==1024 and fps==60
  names=[f.read(32).split(b'\0')[0].decode() for _ in range(count)]
 return n,names
def readback(p,names):
 d=np.fromfile(p,dtype=[('frame','<i4'),('poses','<f4',(len(names),7))])
 assert np.array_equal(d['frame'],np.arange(len(d))) and np.isfinite(d['poses']).all()
 return d['poses'].astype(float)
def command(track,mode=0,w=1920,item=False):
 return [UE,PROJ,'-game','-NativeArms','-Matte',f'-LensTrack={track}',f'-HFOV={HFOV}',f'-ViewModeId={mode}','-ForceRes',f'-ResX={w}',f'-ResY={w*9//16}','-windowed','-NoSplash','-NoScreenMessages','-nosound','-NoLiveCoding','-NoTextureStreaming','-NoErrorReport','-nop4','-ModelContextProtocolPort=9327']+([] if item else ['-NoItem'])
def capture(name,track,mode,w,item):
 n,names=stream_header(track)
 folder=B/name;log=L/'Logs'/(keyV+name+'.ue.log')
 spec=dict(module=sha(DLL),map=sha(PROJ.parent/'Content/Watch/L_Ego.umap'),track=sha(track),mode=mode,width=w,item=item,hfov=HFOV,frames=n)
 receipt=folder/'verified.json';pose=folder/'poses.bin'
 if receipt.exists():
  v=load(receipt);assert v['cfg']==spec and sha(pose)==v['readback'] and len(list(folder.glob('*.jpg')))==n
  return folder
 args=command(track,mode,w,item)+['-ReviewFrames',f'-ReviewRoot={B}',f'-ReviewGroup={name}','-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK','-FPS=60','-BENCHMARKSECONDS=200','-RenderOffscreen','-unattended',f'-abslog={log}']
 print('UE GAME',name,w,n,utc(),flush=True)
 run(args,UE.parent)
 lines=log.read_text(encoding='utf8',errors='replace').splitlines()
 facts=[x.split('LogTemp:')[-1] for x in lines if any(j in x for j in ('DUAL02 CAMERA','RELOAD SOURCE','PROOF frame','HANDS: saved'))]
 cam=next(x for x in facts if 'DUAL02 CAMERA' in x)
 vals=list(map(float,re.findall(r'-?\d+(?:\.\d+)?',cam.split('XYZ=')[1])))
 assert np.allclose(vals,{4:[50,-100,0,0,135,0,HFOV],5:[-50,-100,0,0,45,0,HFOV],6:[0,-100,50,-45,90,0,HFOV]}[mode] if mode else [0,0,0,0,-90,0,HFOV],atol=1e-4),cam
 assert len(readback(pose,names))==n
 assert sorted(p.name for p in folder.glob('*.jpg'))==['%06d.jpg'%i for i in range(n)]
 assert cv2.imread(str(folder/'000000.jpg')).shape==(w*9//16,w,3)
 save(receipt,dict(cfg=spec,readback=sha(pose),log=facts,utc=utc()))
 print('CAM',cam,'ok',name,flush=True)
 return folder
def encode(folder,out,n):
 if not out.exists():
  temp=out.with_suffix('.part.mp4')
  run(['ffmpeg','-y','-v','error','-threads','3','-framerate','60','-start_number','0','-i',folder/'%06d.jpg','-map','0:v','-vf','setsar=1','-frames:v',n,'-c:v','libx264','-crf','11','-threads','6','-preset','veryfast','-an','-g','30','-pix_fmt','yuv420p','-movflags','+faststart',temp])
  temp.replace(out)
 m=probe(out)
 assert (m['width'],m['height'],int(m['nb_frames']),m['avg_frame_rate'])==(3840,2160,n,'60/1')
def shoot(k):
 key=k+'110';main=BASE/'Cases'/key;ref=OLD/'Reference'/(k+'.src')
 head=load(main/'recording.json');rc=load(main/'receipt.json')
 assert head['fixture']==sha(ref) and head['input']==rc['input']==sha(BASE/'Original'/(key+'.mp4'))
 assert sha(main/'template.bin')==head['truth'] and head['fov']==110
 assert rc['rig']==sha(OLD/'Jobs'/key/'Near/delivery.npz') and rc['tracks']==sha(OLD/'Jobs'/key/'Near/fusion.npz')
 assert sha(OLD/'QA'/(key+'-same.src'))==load(main/'rebound.json')['input']
 n,names=stream_header(ref)
 for src,dst in [(BASE/'Original'/(key+'.mp4'),D/'Original'/(k+'-A.mp4')),(ref,T/(k+'-Source.src')),(OLD/'QA'/(key+'-same.src'),T/(k+'-Mono.src'))]:
  if not dst.exists():shutil.copy2(src,dst)
  assert sha(dst)==sha(src)
 folder=capture('Side'+k,T/(k+'-Source.src'),4+V,3840,True)
 a=readback(main/'template.bin',names);b=readback(folder/'poses.bin',names)
 delta=np.linalg.norm(a[...,:3]-b[...,:3],axis=-1)
 assert len(a)==len(b)==n and delta.max()<.0005 and np.max(abs(a[...,3:]-b[...,3:]))<1e-5
 out=D/'Original'/(k+'-B.mp4')
 encode(folder,out,n)
 info=dict(time=utc(),hfov=110,frames=n,FPS=60,centreAcm=[0,0,0],centreBcm=POS,targetBcm=[0,0,50],axes='main optical right/down/forward, cm',K=[[kf(),0,1920],[0,kf(),1080],[0,0,1]],A=rc['input'],B=sha(out))
 save(I/(k+'.json'),info)
 save(E/(k+'-capture.json'),dict(input=info,A=head,B=load(folder/'verified.json'),sameSkeletonBytes=sha(folder/'poses.bin')==sha(main/'template.bin'),peakMm=float(delta.max()*10),allBones=len(names),baseline=rc))
 print('CAPTURED',k,n,float(delta.max()*10),'mm',sha(out),flush=True)
def measure(k):
 # Use the unchanged RGB frontend. Only the two videos and fixed camera calibration enter fusion.
 cal=load(I/(k+'.json'))
 for cam in ('A','B'):
  src=D/'Original'/(k+'-'+cam+'.mp4')
  assert sha(src)==cal[cam]
  target=J/(k+'-'+cam);target.mkdir(exist_ok=True)
  for tag in ['ahead','return']:
   if cam=='A':
    path=OLD/'Jobs'/(k+'110')/(tag+'.npz')
    assert json.loads(str(np.load(path)['config']))['sha']==cal[cam]
    shutil.copyfile(path,target/(tag+'.npz'))
   else:
    print('FAH',k,tag,utc(),flush=True)
    run([sys.executable,'-B','-u',TOOLS/'detect.py',src,target,tag,'--model','fah','--fov','110.0','--edge','1920','--enhance']+(['--reverse','--flip'] if tag=='return' else []),TOOLS.parent,L/'Logs'/(keyV+k+'-B.log'))
   f=np.load(target/(tag+'.npz'));cfg=json.loads(str(f['config']))
   assert cfg['sha']==cal[cam] and cfg['fov']==110 and cfg['model']=='fah' and cfg['edge']==1920 and int(f['n'])==cal['frames']
   print(k,cam,tag,'raw',np.bincount(f['side'],minlength=2),'samples',flush=True)
  run([sys.executable,'-B',TOOLS/'fusion.py',src,target],TOOLS.parent)
if __name__=='__main__':
 for k in sys.argv[2:] or M:
  assert k in M
  if sys.argv[1] in ('shoot','both'):shoot(k)
  if sys.argv[1] in ('measure','both'):measure(k)
