"""Pre-register a second obstacle family on a disjoint two-minute conventional FPS sequence.
No human labels, automatic trajectories, or synthetic masks are used as estimator inputs.
"""
from pathlib import Path
from record import ROOT as R,sha,probe,FLAGS
from datetime import datetime,timezone
from freeze8 import verify
import numpy as np,cv2,json,sys,subprocess as sp,time
D=R/'General';Q=R/'Check';original=D/'Specificity.mp4';movie=D/'Crossing.mp4';root=D/'Crossing'
def now():return datetime.now(timezone.utc).isoformat()
def get(p):return json.loads(p.read_text(encoding='utf8'))
def check(create=False):
 verify()
 path=Q/'extension_lock.json'
 plan=dict(seed=473882,frames=2400,fps=20,size=[1920,1080],center=25,stride=50,hold=[4,8,12,16],transition=4,source=sha(original),model=sha(Q/'locked8.json'),
   files={m:sha(R/'Tools'/(m+'.py'))for m in 'final8 identity8 sustain8 veil8 outside8 ellipse8'.split()},
   approach='Different moving ellipse on an earlier two minutes. The center image may still include part of a hand. Use the same independently estimated lens. Never skip a frame. Compare at 1.25s and every 2.5s, all 48 points. Previously seen source. This altered input is new.')
 if not path.exists()and create:path.write_text(json.dumps(dict(planned=now(),settings=plan),indent=2))
 assert get(path)['settings']==plan
 return plan
def generate():
 a=check(True)
 if movie.exists():
  assert get(Q/'ellipse_events.json')['sha']==sha(movie)
  return
 w,h=a['size'];rng=np.random.default_rng(a['seed'])
 hold=np.tile(a['hold'],12);rng.shuffle(hold)
 cap=cv2.VideoCapture(str(original),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);cv2.setNumThreads(2)
 assert cap.isOpened()and cap.get(7)==a['frames'] and abs(cap.get(5)-20)<.0001
 out=movie.with_suffix('.create.mp4')
 enc=sp.Popen(['ffmpeg','-hide_banner','-v','error','-y','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','20','-i','-','-filter_threads','2','-an','-c:v','libx264','-pix_fmt','yuv420p','-threads','4','-g','40','-preset','veryfast','-crf','17',str(out)],stdin=sp.PIPE,creationflags=FLAGS)
 events=[]
 for i in range(a['frames']):
  ok,im=cap.read();assert ok
  x=i%a['stride'];idx=i//a['stride']
  if x==0:
   yaw=int(rng.integers(-27,28));sgn=int(rng.choice([-1,1]))
   cx=int(rng.uniform(.475,.645)*w);cy=int(rng.uniform(.71,.84)*h)
   ax=int(rng.uniform(.31,.43)*w);ay=int(rng.uniform(.315,.47)*h)
   duration=int(hold[idx])
   grain=rng.normal(0,18,(int(rng.integers(135,380)),int(rng.integers(250,570)))).astype('f')
   grain=cv2.resize(grain,(w+250,h),interpolation=cv2.INTER_CUBIC)
   profile=16*np.cos(np.linspace(0,4*np.pi,w+250)[None,:]+np.linspace(0,52,h)[:,None])
   tint=rng.uniform(52.,191.,(1,1,3))
   plane=np.clip(tint+(grain+profile)[...,None],0,255).astype('u1')
   events.append(dict(frame=i+a['center'],seconds=(i+a['center'])/20,hold=duration/20,x=cx,y=cy,r1=ax,r2=ay,angle=yaw,side=sgn))
  start=a['center']-duration//2;end=start+duration;tr=a['transition']
  t=min(1,(x-start+tr)/tr,(end+tr-x-1)/tr)
  if t>0:
   shift=(x-a['center'])*sgn
   xx=round(cx+shift*6+sgn*(w+ax)*(.5+.5*np.cos(np.pi*t)))
   yy=round(cy+shift*2+h*.27*(1.-t))
   mask=np.zeros((h,w),np.uint8)
   cv2.ellipse(mask,(xx,yy),(ax,ay),yaw,0,360,255,-1)
   offset=125-8*shift
   cv2.copyTo(plane[:,offset:offset+w],mask,im)
  enc.stdin.write(im.tobytes())
  if i%500==0:print('CROSSING',i,flush=True)
 cap.release();enc.stdin.close();assert enc.wait()==0 and int(probe(out)['nb_frames'])==2400
 out.replace(movie)
 (Q/'ellipse_events.json').write_text(json.dumps(dict(sha=sha(movie),events=events),indent=1));print('CREATED',sha(movie),flush=True)
def infer():
 check();assert sha(movie)==get(Q/'ellipse_events.json')['sha']
 import engine8,final8
 from sustain8 import measured
 lens=get(D/'Inference/optics.json')['fov']
 engine8.read_video(movie,root,'full',float(lens))
 engine8.evidence(movie,root)
 first=engine8.recover(root,'game')
 final8.check_edges(movie,root)
 measured(movie,root)
 check()
 receipt=dict(time=now(),lens=lens,source=sha(movie),old=sha(root/'observations.npz'),v8=sha(first/'fusion.npz'),current=sha(root/'extended-audit.npz'),annotations=sha(D/'assessment.json'))
 (Q/'ellipse_end.json').write_text(json.dumps(receipt,indent=2));print('SEALED',receipt,flush=True)
if __name__=='__main__':
 for name in sys.argv[1:]:dict(make=generate,predict=infer,verify=check)[name]()
