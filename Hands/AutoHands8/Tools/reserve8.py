"""Additional non-overlapping time holdout for a post-estimation duplicate verifier.
It is the same conventional console/PC campaign and not an independent game title.
"""
from pathlib import Path
from stages import R
from record import sha,probe,FLAGS
from freeze8 import verify
from datetime import datetime,timezone
import os,sys,numpy as np,json,subprocess as sp,cv2,csv
from identity8 import evaluate
from engine8 import read_video,evidence,recover
D=R/'General';D.mkdir(exist_ok=True)
movie=D/'Specificity.mp4';trial=D/'Inference';Q=R/'Check'
stamp=lambda:datetime.now(timezone.utc).isoformat()
get=lambda p:json.loads(p.read_text(encoding='utf8'))
def check():
 verify()
 doc=get(Q/'identity_lock.json')
 assert doc['algorithm']==sha(R/'Tools/identity8.py')
 return doc
def fixture():
 q=Q/'identity_lock.json';master=R/'Sources/Campaign.mp4'
 verify()
 if not q.exists():
  q.write_text(json.dumps(dict(time=stamp(),algorithm=sha(R/'Tools/identity8.py'),source=sha(master),fps=20,frames=2400,start=710,duration=120,interval=2.5,offset=1.25,design='Separate earlier gameplay, 11:50 to 13:50. Inference sees no time labels. Score the visibility rule as an additional decision after V8.0, not as part of the original blind test. Original 32:40 to 39:40 remains the main video.'),indent=2))
 item=check()
 assert item['source']==get(R/'Sources/Campaign-verified.json')['sha256']
 cmd=['ffmpeg','-v','error','-xerror','-nostdin','-n','-ss',str(item['start']-2),'-threads','3','-i',str(master),'-ss','2','-an','-map','0:v:0','-filter_threads','1','-vf','fps=fps=20:round=near,setsar=1','-frames:v','2400','-pix_fmt','yuv420p','-c:v','libx264','-threads','3','-g','40','-crf','16','-preset','veryfast',str(movie)]
 if not movie.exists():sp.run(cmd,creationflags=FLAGS,check=True)
 d=probe(movie);assert int(d['nb_frames'])==2400 and d['avg_frame_rate']=='20/1'
 cap=cv2.VideoCapture(str(movie));cv2.setNumThreads(2)
 for j in range(4):
  seq=[]
  for i in range(j*12,j*12+12):
   frame=25+i*50;cap.set(1,frame)
   ok,img=cap.read();assert ok
   a=np.zeros((243,400,3),'u1');a[:225]=cv2.resize(img,(400,225),interpolation=cv2.INTER_AREA)
   cv2.putText(a,f'{i+1}:    {frame/20:.2f}s ',(10,239),0,.43,(219,230,231),1,cv2.LINE_AA);seq.append(a)
  cv2.imwrite(str(R/'Review'/('General'+str(j)+'.jpg')),np.vstack([np.hstack(seq[w:w+3])for w in range(0,len(seq),3)]),[1,94])
 cap.release();print('PREPARED',sha(movie),flush=True)
def run():
 check()
 a=get(D/'assessment.json');assert sha(movie)==a['sha256']
 read_video(movie,trial)
 evidence(movie,trial)
 p=recover(trial,'game')
 (Q/'identity_predicted.json').write_text(json.dumps(dict(completed=stamp(),data=sha(p/'fusion.npz'),source=sha(movie),counts=sha(D/'assessment.json')),indent=2))
def results():
 check();cfg=get(D/'assessment.json');ann=get(Q/'identity_predicted.json')
 assert sha(D/'assessment.json')==ann['counts']and sha(trial/'Calibrated/fusion.npz')==ann['data']
 old=dict(np.load(trial/'observations.npz'));prior=dict(np.load(trial/'Calibrated/fusion.npz'))
 removed,details=evaluate(prior,old)
 ref=np.array([int(t)if t!='X'else -1 for t in cfg['visible'].split()]);ids=np.arange(25,2400,50);assert len(ref)==len(ids)
 report=dict(rejectedEpisodes=sum(x['duplicate'] for x in details),rejectedHandFrames=int(removed.sum()))
 rows=[ids,ids/20,ref];valid=ref>=0;yes=ref>0
 for name,ok in [('old',old['valid']),('v8',prior['valid']),('guard',prior['valid']&~removed)]:
  pred=ok[ids].sum(1);rows.append(pred)
  report[name]=dict(n=int(valid.sum()),correctCount=int((pred==ref).sum()),visible=int(yes.sum()),visibleMatch=int(((pred==ref)&yes).sum()),low=int((pred<ref).sum()),high=int(((pred>ref)&valid).sum()),emptyCorrect=int(((ref==0)&(pred==0)).sum()),twoHandVisible=int((ref==2).sum()),twoHandMatch=int(((ref==2)&(pred==2)).sum()))
 (Q/'identity_result.json').write_text(json.dumps(report,indent=2))
 with (Q/'identity_count.csv').open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerow('frame seconds original prior_v7 v8 guarded'.split());w.writerows(zip(*rows))
 print('HELD OUT',report,flush=True)
if __name__=='__main__':
 for c in sys.argv[1:]:dict(fixture=fixture,run=run,score=results)[c]()