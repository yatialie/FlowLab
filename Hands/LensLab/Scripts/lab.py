"""Test harness for a fixed physical camera. All lengths in centimetres in the fixture."""
import sys,time,os,struct,shutil,datetime as dt,subprocess as sp,json,hashlib
from pathlib import Path
import numpy as np,cv2
from scipy.spatial.transform import Rotation as Rot
L=Path(__file__).resolve().parents[1];R=L.parent/'AutoHands8';sys.path.insert(0,str(R/'Tools'))
from record import sha,probe,FLAGS
from stages import step
D=Path((L/'Output.txt').read_text(encoding='utf-8-sig').strip());A=L/'Reference';B=L/'Render';J=L/'Jobs';Q=L/'QA';E=D/'Checks'
Engine=Path('C:/Program Files/Epic Games/UE_5.9/Engine')
UE=Engine/'Binaries/Win64/UnrealEditor.exe';Proj=L/'Stage/NightShift.uproject'
C=D/'Clips';FOVS=(90,110,130);MOVES=('Rifle','Pistol')
for p in (C,Q,E,J):p.mkdir(exist_ok=True,parents=True)
def load(path):return json.loads(Path(path).read_text(encoding='utf8'))
def store(path,x):Path(path).write_text(json.dumps(x,ensure_ascii=False,indent=1),encoding='utf8')
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def execute(args,cwd=L,timeout=600):
 rc=sp.run([str(y)for y in args],cwd=str(cwd),creationflags=FLAGS,timeout=timeout)
 if rc.returncode:raise RuntimeError((rc.returncode,args))
def ff(*args):execute(['ffmpeg','-hide_banner','-nostdin','-v','error','-y',*args])
def cp(a,b):b.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(a,b)
def mag(x):return np.linalg.norm(x,axis=-1)
def tr(Q):return np.swapaxes(Q,-1,-2)
def hf(f,w=3840):return w/(2.*np.tan(np.deg2rad(f/2)))
def project(X,f,w=3840):
 return X[...,:2]/X[...,2:].clip(.001)*hf(f,w)+[.5*w,w*9/32]
def components(k):return [['hand_'+s]+[f+'_%02d_'%j+s for f in ('thumb','index','middle','ring','pinky') for j in (1,2,3)]for s in ('l','r')]
def fixture(k,origin=(-6.,2.,166.),yaw=102.,pitch=-30.):
 a=load(A/(k+'.json'));names=a['bones'];v=np.asarray(a['sequence'])[:-1]
 t=v[:,:,:3];q=Rot.from_quat(v[:,:,3:7].reshape(-1,4)).as_matrix().reshape(*t.shape[:2],3,3)
 assert np.max(np.abs(v[:,[j for j,nm in enumerate(names)if nm!='weapon_l'],7:]-1))<.003
 Y,P=np.deg2rad([yaw,pitch]);forward=np.array([np.cos(P)*np.cos(Y),np.cos(P)*np.sin(Y),np.sin(P)])
 right=np.array([-np.sin(Y),np.cos(Y),0.]);up=np.cross(forward,right)
 matrix=np.stack([right,-forward,up])
 assert np.isclose(np.linalg.det(matrix),1.)
 X=(t-origin)@matrix.T;M=matrix@q
 def quat(y):return Rot.from_matrix(y.reshape(-1,3,3)).as_quat().reshape(*y.shape[:-2],4)
 # The template's right-hand socket uses +X along the prop. Engine prop mesh points +Y.
 prop=names.index('weapon_r');item=M[:,prop]@Rot.from_euler('z',-90,degrees=True).as_matrix()
 itempose=np.concatenate([X[:,prop],quat(item)],axis=-1)
 order=['root']+load(Q/'names.json');ids=[names.index(j) for j in order]
 body=np.concatenate([X[:,ids],quat(M[:,ids])],axis=-1)
 fps=a['fps'];count=len(X)
 file=A/(k+'.src')
 with file.open('wb')as stream:
  stream.write(struct.pack('<iiiif',1024,count,len(ids),int(k=='Rifle'),fps))
  for name in order:stream.write(struct.pack('32s',name.encode('ascii')))
  stream.write(np.concatenate((itempose[:,None],body),axis=1).astype('<f4').tobytes())
 store(A/(k+'-view.json'),dict(sequence=a['source'],duration=a['length'],n=count,fps=fps,skeleton=order,source=sha(A/(k+'.json')),fixture=sha(file),eyeCm=origin,yaw=yaw,pitch=pitch,roll=0.,worldToStage=matrix.tolist(),movedSubjectNotCamera=True,originCm=[0.,0.,0.],forward=[0.,-1.,0.],imageAxes=['+X','-Z','-Y'],dimensions=[3840,2160],prop='Rigid template prop on animated weapon_r, no separate magazine motion.'))
 np.savez(A/(k+'-points.npz'),world=X[:,ids],rotation=M[:,ids],item=itempose,names=order)
 print('FIXTURE',k,count,len(ids),flush=True)
def readback(k,folder):
 meta=load(A/(k+'-view.json'));names=meta['skeleton'];m=np.load(A/(k+'-points.npz'));cols=np.dtype([('frame','<i4'),('pose','<f4',(len(names),7))])
 arr=np.fromfile(folder/'poses.bin',dtype=cols);frame=arr['frame'];poses=arr['pose'].astype(float)
 idx=[names.index(n)for side in components(k)for n in side]
 coords=poses[:,:,:3];angles=Rot.from_quat(poses[:,idx,3:].reshape(-1,4)).as_matrix().reshape(len(frame),2*16,3,3)
 delta=mag(coords[:,idx]-m['world'][frame][:,idx])*10
 dist=np.rad2deg(Rot.from_matrix((tr(angles)@m['rotation'][frame][:,idx]).reshape(-1,3,3)).magnitude())
 return frame,coords,angles,dict(centres=32,samples=len(frame),peakMm=float(delta.max()),peakDeg=float(dist.max()))
def capture(k,f,mode='Native',skip=1,w=3840,matte=False,hide=False):
 # Capture a true UE viewport. No after-the-fact crop or camera movement.
 label=mode+k+str(f);dest=B/label;file=A/(k+'.src');m=load(A/(k+'-view.json'));n=m['n'];fps=m['fps'];log=L/'Logs'/(label+'.ue.log')
 command=[UE,Proj,'-game','-NativeArms',f'-LensTrack={file}',f'-HFOV={f}','-ReviewFrames',f'-ReviewRoot={B}','-ReviewGroup='+label,'-ReviewStart=0',f'-ReviewEnd={n}',f'-ReviewStride={skip}','-BENCHMARK',f'-FPS={fps}','-BENCHMARKSECONDS=120','-RenderOffscreen','-ForceRes',f'-ResX={w}',f'-ResY={w*9//16}','-windowed','-NoSplash','-NoScreenMessages','-nosound','-NoLiveCoding','-NoTextureStreaming','-unattended','-NoErrorReport','-nop4','-ModelContextProtocolPort=8979',f'-abslog={log}']
 if matte:command.append('-Matte')
 if hide:command.append('-NoItem')
 want=list(range(0,n,skip));sig=dict(executable=sha(L/'Stage/Binaries/Win64/UnrealEditor-NightShift.dll'),track=sha(file),w=w,fov=f,fps=fps,matte=matte,hide=hide,skip=skip)
 ready=dest/'complete.json'
 if ready.is_file():
  assert load(ready)['config']==sig
  return dest
 t0=time.time();print('UE CAPTURE',label,w,len(want),flush=True);execute(command,UE.parent)
 assert (dest/'poses.bin').exists(),log
 frames,points,angles,quality=readback(k,dest)
 assert frames.tolist()==want and quality['peakMm']<.02 and quality['peakDeg']<.01,quality
 assert [int(p.stem)for p in sorted(dest.glob('*.jpg'))]==want
 assert all(cv2.imread(str(dest/('%06d.jpg'%p))).shape[:2]==(w*9//16,w) for p in (want[0],want[-1]))
 print('MEASURED',label,quality,round(time.time()-t0,1),flush=True)
 store(ready,dict(config=sig,actual=quality,poses=sha(dest/'poses.bin')))
 return dest
if __name__=='__main__':
 op=sys.argv[1]
 if op=='make':
  for k in MOVES:fixture(k)
 elif op=='test':capture(sys.argv[2],int(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),'matte' in sys.argv,'hide'in sys.argv)
