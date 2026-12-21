"""Precommitted third stress check. No test labels enter the video degradation or inference."""
from pathlib import Path
from seal2 import seal,release_hash,now
from record import sha,probe,ROOT
from pairs import Archive
from stages import step
import json,sys,numpy as np,cv2,subprocess as sp,hashlib
R=ROOT;B=R/'Bench'
def snapshot():
 files=release_hash()
 for k in ('domain','follow','presence','rescue','production','solve','separate','stabilize','depth','ordering','skincheck','observe','independent'):
  files['Tools/'+k+'.py']=sha(R/'Tools'/(k+'.py'))
 files['Models/trust.npz']=sha(R/'Models/trust.npz')
 return files
def generate():
 seal()
 spec={'Brush':'paint_clean_brush/12','Four':'play_reset_connect_four/11'}
 seed=43767;n=720;total=n*len(spec)
 record=R/'Check/heldout_lock.json'
 if not record.exists():record.write_text(json.dumps(dict(time=now(),files=snapshot(),seed=seed,sources=spec,framesPerTask=n),indent=1))
 assert snapshot()==json.loads(record.read_text())['files']
 arc=Archive('test')
 for k,p in spec.items():assert arc.get(p,B/'unseen',k)
 out=R/'Data/Screen.mp4';rng=np.random.default_rng(seed)
 proc=sp.Popen(['ffmpeg','-v','error','-y','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','30','-i','-','-filter_threads','2','-threads','4','-c:v','libx264','-crf','12','-preset','veryfast','-g','30','-pix_fmt','yuv420p',str(out)],stdin=sp.PIPE)
 cv2.setNumThreads(2);quad=[];seq=[]
 for key in spec:
  v=cv2.VideoCapture(str(B/'unseen'/(key+'.mp4')))
  begin=(int(v.get(7))-n)//2;assert begin>=0
  v.set(1,begin);seq.append(dict(name=key,start=begin,count=n))
  for t in range(n):
   good,img=v.read();assert good
   phase=t%40
   if phase==0:
    width=rng.uniform(350,770);height=rng.uniform(460,910)
    yaw=rng.uniform(-64,64);center=rng.uniform([460,366],[1510,850]);vel=rng.uniform(-22,22,size=2)
    duration=int(rng.choice([5,8,11,14,17]))
    tone=rng.uniform([45,60,51],[195,165,200]).astype('f')
    # Textured moving panel, not a blank rectangle. Its motion is unrelated to any hand position.
    patch=cv2.resize(rng.normal(0.,13.,(84,128,1)).astype('f'),(1920,1080))
    patch=((patch+np.linspace(-15,15,1920))[...,None]+tone).clip(0,255).astype('u1')
   points=np.full((4,2),-1,'i')
   if 9<=phase<9+duration:
    mid=center+vel*(phase-9-duration/2)
    points=cv2.boxPoints((tuple(mid),(width,height),yaw+float(phase)*.97)).round().astype('i')
    mask=np.zeros(img.shape[:2],'u1');cv2.fillConvexPoly(mask,points,255)
    cv2.copyTo(patch,mask,img)
   quad.append(points);proc.stdin.write(img.tobytes())
  v.release()
 proc.stdin.close();assert proc.wait()==0 and int(probe(out)['nb_frames'])==total
 np.save(B/'heldout_panel.npy',np.array(quad))
 (B/'heldout_screen.json').write_text(json.dumps(dict(source=seq,digest=sha(out),n=total),indent=2))
 print('BLIND INPUT',total,flush=True)
def run():
 from observe import estimate
 from rescue import ingest
 from domain import produce
 from follow import run as optical
 src=R/'Data/Screen.mp4';base=R/'Runs/Screen'
 lock=json.loads((R/'Check/heldout_lock.json').read_text())
 assert lock['files']==snapshot() and sha(src)==json.loads((B/'heldout_screen.json').read_text())['digest']
 estimate(src,base)
 new=ingest(src,base)
 step('reconstruct',new);step('continuity',src,new)
 produce(src,new);optical(src,new)
 assert lock['files']==snapshot()
 (R/'Check/heldout_end.json').write_text(json.dumps(dict(finished=now(),motion=sha(new/'Tracked/fusion.npz'),software=sha(R/'Check/heldout_lock.json'))))
 print('FROZEN PREDICTIONS OK',flush=True)
if __name__=='__main__':
 if sys.argv[1]=='make':generate()
 else:run()