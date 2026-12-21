"""Held-out moving occluders. Sequence windows and shape are selected with no reference coordinates."""
from pathlib import Path
from pairs import Archive
import cv2,sys,json,subprocess as sp,time,numpy as np
from record import sha
R=Path(__file__).resolve().parents[1];B=R/'Bench';D=R/'Data'
def prepare():
 if not Archive('test').get('rake_smooth_zen_garden/1',B/'unseen','Rake'):raise OSError('archive unavailable')
 tags=['Board','Rake'];count=1050
 output=D/'Sweep.mp4'
 proc=sp.Popen(['ffmpeg','-nostdin','-y','-v','error','-f','rawvideo','-pixel_format','bgr24','-video_size','1920x1080','-framerate','30','-i','-','-filter_threads','2','-c:v','libx264','-threads','4','-crf','12','-pix_fmt','yuv420p','-preset','veryfast','-g','30',str(output)],stdin=sp.PIPE)
 rng=np.random.default_rng(618312)
 circles=[];records=[];cv2.setNumThreads(1)
 for i,key in enumerate(tags):
  v=cv2.VideoCapture(str(B/'unseen'/(key+'.mp4')));assert int(v.get(7))>=count
  start=(int(v.get(7))-count)//3
  v.set(1,start)
  records.append(dict(seq=key,first=i*count,start=start,count=count))
  for j in range(count):
   ok,im=v.read();assert ok
   local=j%42
   if local==0:
    duration=int(rng.choice([4,7,10,13,16]))
    cx=float(rng.uniform(.19,.81))*1920;cy=rng.uniform(.35,.79)*1080
    vx=rng.uniform(-32,32);vy=rng.uniform(-15,15)
    rx=int(rng.choice([190,290,400,530]));ry=int(rng.choice([180,230,290,380]))
    color=tuple(int(q) for q in rng.integers(45,192,3))
   if 10<=local<10+duration:
    t=local-10-duration*.5
    xc,yc=int(cx+vx*t),int(cy+vy*t)
    cv2.ellipse(im,(xc,yc),(rx,ry),0,0,360,color,-1)
    cv2.ellipse(im,(xc,yc),(rx-4,ry-4),0,0,360,(21,43,34),5)
    for scale in [.70,.73]:
     cv2.ellipse(im,(xc,yc),(int(rx*scale),int(ry*scale)),0,0,360,tuple(min(255,q+21) for q in color),4)
    circles.append((xc,yc,rx,ry,duration))
   else:circles.append((0,0,0,0,0))
   proc.stdin.write(im.tobytes())
  v.release()
 proc.stdin.close()
 assert proc.wait()==0
 np.save(B/'ellipses.npy',np.array(circles))
 (B/'sweep.json').write_text(json.dumps(dict(parts=records,seed=618312,sha=sha(output),fps=30),indent=2))
 print('SCOPE',len(circles),'frames')
if __name__=='__main__':prepare()
