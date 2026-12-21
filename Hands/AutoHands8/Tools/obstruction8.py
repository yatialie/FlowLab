"""Supplementary counting test using only the NON-VR run. Inference sees no labels.
Uniform input sampling at exactly 20 Hz. Same PTS as all 84 pre-registered audit frames.
The played and published 60 Hz recording remains completely untouched.
"""
from pathlib import Path
from datetime import datetime,timezone
import sys,time,json,os,hashlib,csv
import numpy as np,cv2,subprocess as sp
from stages import R,step
from record import sha,probe,FLAGS
from freeze8 import verify
from engine8 import read_video,evidence,recover
Q=R/'Check';D=R/'Obstruction';S=D/'Controlled.mp4';work=D/'Work'
def stamp():return datetime.now(timezone.utc).isoformat()
def get(f):return json.loads(f.read_text(encoding='utf8'))
def create():
 D.mkdir(exist_ok=True);core=verify()
 plan=get(Q/'campaign-presurvey.json')
 assert plan['source']==sha(R/'Data/Campaign.mp4')
 job=dict(planned=stamp(),fps=20,sourceFrames=25200,frames=8400,seed=156304,width=1920,height=1080,interval=5,offset=2.5,plateau=[4,8,12,16],fullScreenHeightRatio=.78,transition=4,template='Moving textured obstacle from the lower edge. Every character hand, if any, can only be estimated at the test point. No labels or forecast coordinates are read. No training.',source=plan['source'],priorSurvey=sha(Q/'campaign-presurvey.json'),program=sha(Path(__file__)),core=sha(Q/'locked8.json'))
 record=Q/'obstacle_plan.json'
 if not record.exists():record.write_text(json.dumps(job,indent=2))
 job=get(record)
 assert sha(Path(__file__))==job['program']
 if S.exists():return
 tmp=S.with_suffix('.write.mp4');w=1920;h=1080
 rng=np.random.default_rng(job['seed'])
 cap=cv2.VideoCapture(str(R/'Data/Campaign.mp4'),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','20','-i','-','-filter_threads','2','-an','-c:v','libx264','-preset','veryfast','-crf','17','-threads','4','-g','40','-pix_fmt','yuv420p',str(tmp)]
 enc=sp.Popen(cmd,stdin=sp.PIPE,creationflags=FLAGS)
 cv2.setNumThreads(2);events=[];durations=np.repeat(np.array(job['plateau']),21)
 rng.shuffle(durations)
 for i in range(job['frames']):
  if i and (not cap.grab()or not cap.grab()):raise EOFError
  ok,im=cap.read()
  if not ok:raise EOFError
  cycle=i//100;phase=i%100
  if phase==0:
   color=rng.uniform(63.,174.,3);grain=cv2.resize(rng.normal(0,21,(168,326)).astype('f'),(w+196,h))
   texture=(color+grain[...,None]+np.sin(np.linspace(0,130,w+196))[None,:,None]*11).clip(0,255).astype('u1')
   speed=int(rng.integers(3,8));length=int(durations[cycle])
   events.append(dict(frame=i+50,sourceFrame=(i+50)*3,seconds=(i+50)/20,secondsFullyRaised=length/20))
  p0=50-length//2;p1=p0+length;rise=job['transition']
  alpha=np.clip(min((phase-p0+rise)/rise,(p1-1+rise-phase)/rise),0,1)
  if alpha>0:
   height=int(.5*(1-np.cos(alpha*np.pi))*h*job['fullScreenHeightRatio'])
   shift=(phase-(p0-rise))*speed
   im[-height:]=texture[:height,shift:shift+w]
  enc.stdin.write(im.tobytes())
  if i%800==0:print('COVER',i,job['frames'],flush=True)
 enc.stdin.close();assert enc.wait()==0;cap.release()
 assert int(probe(tmp)['nb_frames'])==8400
 tmp.replace(S)
 (Q/'obstacle_events.json').write_text(json.dumps(dict(movie=sha(S),exposures=events),indent=1))
 print('BUILT',sha(S),flush=True)
def run():
 verify();record=get(Q/'obstacle_plan.json')
 assert record['program']==sha(Path(__file__))and sha(S)==get(Q/'obstacle_events.json')['movie']
 # Same optics on clear and obscured copies. Read the automatically estimated RGB FOV only.
 lens=get(R/'Full/Campaign/optics.json')['fov']
 read_video(S,work,'full',lens)
 evidence(S,work)
 p=recover(work,'game')
 result=dict(finished=stamp(),v7=sha(work/'observations.npz'),v8=sha(p/'fusion.npz'),lens=lens,source=sha(S))
 (Q/'obstacle_end.json').write_text(json.dumps(result,indent=2));print('PREDICTED',result,flush=True)
def evaluate():
 verify();job=get(Q/'obstacle_plan.json');run=get(Q/'obstacle_end.json')
 assert sha(R/'Bench/game_audit.json')==get(Q/'campaign-presurvey.json')['audit']
 assert run['v8']==sha(work/'Calibrated/fusion.npz')and run['v7']==sha(work/'observations.npz')
 positions=get(Q/'obstacle_events.json')['exposures']
 expected=np.array([-1 if t=='X'else int(t) for t in get(R/'Bench/game_audit.json')['Campaign'].split()])
 at=np.array([x['frame']for x in positions]);duration=np.array([x['secondsFullyRaised']for x in positions])
 assert np.array_equal(at*3,get(R/'Bench/Campaign-ids.json'))
 report={};columns=[np.arange(len(at)),at,at*3,expected,duration]
 for key,path in [('baseline',work/'observations.npz'),('v8',work/'Calibrated/fusion.npz')]:
  data=dict(np.load(path));num=data['valid'][at].sum(1);det=data['obs'][at].sum(1)
  columns.extend([num,det]);groups={}
  for tag,which in [('all',expected>=0),('positive',expected>0),('noHand',expected==0)]+[(str(d), (expected>0)&(duration==d))for d in np.unique(duration)]:
   ref=expected[which];got=num[which];measured=det[which]
   groups[tag]=dict(n=int(len(got)),correctCount=int((ref==got).sum()),shortfall=int((got<ref).sum()),excess=int((got>ref).sum()),noOutput=int((got==0).sum()),estimatedHandFrames=int(np.sum(got-measured)),measuredHandFrames=int(measured.sum()))
  report[key]=groups
 print('MASKED COUNTS',report,flush=True)
 (Q/'obstacle_results.json').write_text(json.dumps(report,indent=2))
 with (Q/'obstacle_counts.csv').open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerow('index test_frame source_frame source_count plateau_s base_shown base_observed v8_shown v8_observed'.split())
  w.writerows(zip(*columns))
if __name__=='__main__':
 for cmd in sys.argv[1:]:dict(create=create,run=run,report=evaluate)[cmd]()