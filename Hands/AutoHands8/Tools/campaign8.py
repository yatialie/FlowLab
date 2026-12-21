"""Input-only preparation. Start at the ordinary first-person portion of The Runner.
No frames are chosen using a detector, pose quality or contact result."""
from freeze8 import verify
from record import probe,sha,ROOT as R,FLAGS
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess as sp,numpy as np,cv2,sys
src=R/'Sources/Campaign.mp4';out=R/'Data/Campaign.mp4'
def cutoff():
 lock=verify()
 ref=json.loads((R/'Sources/Campaign-verified.json').read_text(encoding='utf8'));assert sha(src)==ref['sha256']==lock['sourceSha256']
 p=R/'Check/Campaign-interval.json'
 if not p.exists():p.write_text(json.dumps(dict(utc=datetime.now(timezone.utc).isoformat(),source=ref['source'],input=ref['sha256'],start=1960,seconds=420,fps=60,policy='Contiguous campaign gameplay, chosen from full recording thumbnail survey before hand inference. No internal cuts by this pipeline. Fixed label grid every 5 s starting at 2.5 s.'),indent=2))
 return json.loads(p.read_text()),ref
def convert():
 job,ref=cutoff();n=job['fps']*job['seconds']
 args=['ffmpeg','-v','error','-xerror','-nostdin','-n','-ss',str(job['start']-2),'-threads','4','-i',str(src),'-ss','2','-filter_threads','2','-map','0:v:0','-vf','fps=fps=60:round=near,setsar=1','-frames:v',str(n),'-an','-sn','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-threads','6','-crf','15','-maxrate','23M','-bufsize','48M','-g','48','-movflags','+faststart',str(out)]
 print('BEGIN',job,flush=True)
 if not out.exists():sp.run(args,creationflags=FLAGS,check=True)
 m=probe(out,True)
 assert [int(m['nb_frames']),int(m['nb_read_frames']),m['avg_frame_rate'],m['width'],m['height']]==[n,n,'60/1',1920,1080]
 m.update(original=ref['filename'],offsetSeconds=job['start'],sampledSeconds=job['seconds'],source=ref['source'],credit=ref['credit'],license=ref['license'],sha256=sha(out),verifiedRecordingSha256=ref['sha256'])
 (R/'Check/Campaign-source.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf8')
 print('CHECKED',m,flush=True)
def sheets():
 cv2.setNumThreads(2);cap=cv2.VideoCapture(str(out),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 n=int(cap.get(7));ids=list(range(150,n,300));assert len(ids)==84
 (R/'Bench/Campaign-ids.json').write_text(json.dumps(ids))
 for group in range(7):
  samples=[]
  for j,frame in enumerate(ids[group*12:group*12+12]):
   cap.set(1,frame);ok,im=cap.read();assert ok
   canvas=np.zeros((272,448,3),np.uint8)
   canvas[:252]=cv2.resize(im,(448,252),interpolation=cv2.INTER_AREA)
   cv2.putText(canvas,'Sample %02d   |    %.1fs    |    F%d'%(j+1+12*group,frame/60,frame),(10,268),0,.45,(229,222,200),1,cv2.LINE_AA)
   samples.append(canvas)
  sheet=np.vstack([np.hstack(samples[q:q+3]) for q in range(0,len(samples),3)])
  cv2.imwrite(str(R/'Review'/('Scan'+str(group)+'.jpg')),sheet,[1,95])
  print('SHEET',group,flush=True)
 cap.release()
if __name__=='__main__':
 if 'convert' in sys.argv:convert()
 if 'review' in sys.argv:sheets()