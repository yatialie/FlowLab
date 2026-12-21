"""The action sample is a time selection on the final paired film. Never select the halves independently."""
from courtyard_delivery import *
import cv2
from fractions import Fraction
def scenes():
 seg=read(E/'scenes.json')['scenes']
 parts=np.concatenate([np.arange(x['a'],x['b']) for x in seg])
 assert len(parts)==43*30 and (np.diff(parts)>0).all()
 return seg,parts
def sample():
 segments,parts=scenes()
 video=C/'Courtyard-Compare.mp4';out=C/'Outlast-43s.mp4';tmp=C/'Outlast-43s.partial.mp4'
 assert sha(E/'scenes.json')==read(E/'spot-lock.json')['events']
 vf="select='"+'+'.join("between(n,%d,%d)"%(z['a'],z['b']-1) for z in segments)+"',setpts=N/(30*TB)"
 print('EXCERPT',len(parts),flush=True)
 opts=['-c:v','h264_nvenc','-preset','p5','-cq','16','-b:v','0','-maxrate','70M','-bufsize','110M']
 config=['ffmpeg','-y','-hide_banner','-nostdin','-loglevel','error','-threads','4','-i',video,'-filter_threads','2','-map','0:v:0','-vf',vf,'-an','-sn','-pix_fmt','yuv420p','-r','30','-g','30','-frames:v',str(len(parts))]
 tail=['-movflags','+faststart',tmp]
 try:run(*config,*opts,*tail)
 except sp.CalledProcessError:run(*config,'-c:v','libx264','-preset','veryfast','-crf','14','-threads','5',*tail)
 meta=probe(tmp)
 assert int(meta['nb_frames'])==len(parts)and meta['width']==3840 and meta['height']==1200 and Fraction(meta['avg_frame_rate'])==30
 tmp.replace(out);print('CLIP READY',meta,flush=True)
 records=[];cursor=0
 for entry in segments:
  a,b=entry['a'],entry['b']
  records.append([cursor,round(cursor/30,3),entry['title'],a,b,round(a/30,3),round(b/30,3)]);cursor+=b-a
 table(E/'excerpt.csv','excerpt_frame excerpt_seconds action source_frame_start source_end_exclusive source_seconds source_end_seconds',records)
def verify_extract():
 segments,parts=scenes();video=C/'Courtyard-Compare.mp4';out=C/'Outlast-43s.mp4'
 cv2.setNumThreads(2)
 reader=lambda q:cv2.VideoCapture(str(q),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 s=reader(video);x=reader(out);checks=[]
 thumb=lambda z:cv2.resize(z,(320,100),interpolation=cv2.INTER_AREA).astype('f')
 for item in segments:
  a,b=item['a'],item['b']
  s.set(1,a)
  for i in range(a,b):
   ok,full=s.read();ok2,sample=x.read()
   assert ok and ok2
   checks.append([len(checks),i,float(np.abs(thumb(full)-thumb(sample)).mean())])
  print('VERIFY HIGHLIGHTS',len(checks),flush=True)
 assert not x.read()[0]
 s.release();x.release()
 assert [p[1]for p in checks]==parts.tolist()
 worst=max(row[2]for row in checks)
 print('EXCERPTS MATCH',len(checks),worst,flush=True)
 assert worst<3.1
 table(E/'excerpt-check.csv','short_frame full_frame mean_absolute_color_delta',checks)
 store(E/'excerpt-check.json',dict(samples=len(checks),sourceHash=sha(video),highlightsHash=sha(out),worstMeanAbsoluteColorDelta=worst,selection=sha(E/'scenes.json')))
def still(frame):
 i=int(frame);assert 0<=i<6300
 run('ffmpeg','-v','error','-nostdin','-y','-ss','%.7f'%(i/30.),'-threads','2','-i',C/'Courtyard-Compare.mp4','-map','0:v:0','-vf','scale=1920:-2:flags=lanczos','-frames:v','1','-q:v','2',D/'Preview.jpg')
 store(E/'preview.json',dict(frame=i,seconds=i/30))
def inspect():
 # Visual QA sheet of all action chapters, including missed moments.
 segments,parts=scenes();cap=cv2.VideoCapture(str(C/'Courtyard-Compare.mp4'),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);cv2.setNumThreads(2)
 slides=[]
 for row in segments:
  cap.set(1,row['a'])
  for i in range(row['a'],row['b']):
   assert cap.grab()
   if i%15!=7:continue
   ok,im=cap.retrieve();assert ok
   tile=cv2.resize(im,(592,185),interpolation=cv2.INTER_AREA)
   plate=np.zeros((205,592,3),'u1');plate[:185]=tile
   cv2.putText(plate,f'Frame {i:04}    {i/30:.2f}s',(5,200),0,.44,(196,241,224),1,cv2.LINE_AA)
   slides.append(plate)
 cap.release()
 for j in range(0,len(slides),12):
  cells=slides[j:j+12]
  if len(cells)%2:cells.append(np.zeros_like(cells[0]))
  cv2.imwrite(str(R/'Review'/('CourtyardUE'+str(j//12)+'.jpg')),np.vstack([np.hstack(cells[k:k+2])for k in range(0,len(cells),2)]),[cv2.IMWRITE_JPEG_QUALITY,92])
 print('REVIEW SHEETS',len(slides),flush=True)
if __name__=='__main__':
 for k in sys.argv[1:]:
  if k.isdigit():still(k)
  else:dict(excerpt=sample,verify=verify_extract,sheets=inspect)[k]()
