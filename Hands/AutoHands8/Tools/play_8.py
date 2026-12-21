"""Start the deployed UE program by clip name, independently verify a normal play-through and a fixed frame."""
from reel8 import *
from runtime_pose8 import fk
from pathlib import Path
from scipy.spatial.transform import Rotation
from record import FLAGS
import numpy as np,time,subprocess as sp,cv2
def launch(k,mode):
 launcher=D/'Windows/NightShift.exe'
 stem=('00_' if k=='Campaign' else '')+k
 track=D/'Windows/NightShift/Content/Takes'/(stem+'.ahp')
 src,r,work,dest=setup(k)
 exe=D/'Windows/NightShift/Binaries/Win64/NightShift.exe'
 assert sha(exe)==sha(PLAYER) and sha(track)==sha(dest/(k+'.ahp'))
 n=get(dest/'summary.json')['frames'];rate=get(dest/'summary.json')['fps']
 log=R/'Logs'/('Local-'+k+'-'+mode+'.log')
 args=[str(launcher),'-game','-RenderOffscreen',f'-Take={stem}','-windowed','-ForceRes','-NoSplash','-NoScreenMessages','-NoTextureStreaming','-NoLiveCoding','-unattended','-nosound','-NoErrorReport',f'-abslog={log}']
 if mode=='live':
  args+=['-AutoCheck','-ExecCmds=t.MaxFPS 60','-ResX=1920','-ResY=1080']
 elif mode=='startup':
  where=R/'Check'/('Startup-'+k+'-'+str(time.time_ns()));where.mkdir(exist_ok=True)
  # Inspect one normal menu frame from the actual action stream. No timing adjustment.
  if k=='Campaign':
   a=np.load(dest/'Hands.npz');found=np.flatnonzero(a['obs'].all(1))
   if not len(found):found=np.flatnonzero(a['valid'].any(1))
   idx=int(found[len(found)//2])if len(found)else 0
  else:idx=2550 if k=='Arcade'else 4650
  args+=['-ReviewFrames',f'-ReviewStart={idx}',f'-ReviewEnd={idx+1}',f'-ReviewRoot={where}',f'-ReviewGroup={k}','-ResX=1920','-ResY=1080','-BENCHMARK','-FPS=60']
 else:raise ValueError(mode)
 start=time.time()
 code=sp.run(args,cwd=launcher.parent,creationflags=FLAGS,timeout=n/rate+150).returncode
 stamp=time.time()-start
 lines=log.read_text(encoding='utf8',errors='replace').splitlines()
 facts=[x for x in lines if any(y in x for y in ['HANDS: loaded','HANDS: played','t.MaxFPS =','LogExit: Exiting.','PROOF frame'])]
 assert not code and any(('Content/Takes/'+stem+'.ahp')in x.replace('\\','/')and f'{n} frames' in x for x in facts),facts
 info=dict(facts=facts,seconds=n/rate,frames=n,app=sha(exe),clip=sha(track),elapsed=round(stamp,2))
 if mode=='live':
  assert any(f'through {n/rate:.4f}' in x for x in facts) and any('LogExit: Exiting.' in x for x in facts),facts
 else:
  dt=np.dtype([('frame','<i4'),('p','<f4',(66,7))])
  one=np.fromfile(where/k/'poses.bin',dt);data=np.fromfile(dest/'UE-pose.bin',dt)
  assert len(one)==1 and one['frame'][0]==idx==data['frame'][idx]
  a=one['p'][0].astype(float);b=data['p'][idx].astype(float)
  dist=np.max(np.linalg.norm(a[:,:3]-b[:,:3],axis=-1))*10.
  angle=np.max(np.degrees((Rotation.from_quat(a[:,3:]).inv()*Rotation.from_quat(b[:,3:])).magnitude()))
  jpeg=where/k/('%06d.jpg'%idx);img=cv2.imread(str(jpeg))
  cap=cv2.VideoCapture(str(C/(k+'-UE.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);cap.set(1,idx)
  valid,frame=cap.read();cap.release()
  assert valid and img.shape==(1080,1920,3) and frame.shape==(1440,2560,3)
  small=lambda g:cv2.resize(g,(192,108),interpolation=cv2.INTER_AREA).astype('f')
  hue=float(np.abs(small(img)-small(frame)).mean())
  assert hue<6. and dist<.01 and angle<.01 and img.max()>60
  info.update(sample=idx,imageMeanDifference=hue,peakMm=float(dist),peakDeg=float(angle))
  copy(jpeg,Q/(k+'-start.jpg'))
 (Q/(k+'-'+mode+'.json')).write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
 print(k,mode,'OK',stamp,flush=True)
if __name__=='__main__':
 for k in sys.argv[2:]:launch(k,sys.argv[1])