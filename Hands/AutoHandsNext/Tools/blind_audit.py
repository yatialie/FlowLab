"""Systematic, source-only contact sheets. No detector inputs. Human-eye review for evaluation only."""
import numpy as np,cv2,sys,json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def make(key):
 v=cv2.VideoCapture(str(R/'Data'/(key+'.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);w=452;h=254
 rate=v.get(5);total=int(v.get(7));ids=np.arange(150,total,300,dtype=int)
 ims=[];cv2.setNumThreads(2)
 for k,i in enumerate(ids):
  v.set(1,int(i));ok,im=v.read();assert ok
  m=cv2.resize(im,(w,h),interpolation=cv2.INTER_AREA)
  frame=np.zeros((h+22,w,3),np.uint8);frame[:h]=m
  cv2.putText(frame,f'{key}  #{k+1:02d}    {i/rate:6.1f} s    F{i}',(8,h+16),cv2.FONT_HERSHEY_SIMPLEX,.5,(230,223,199),1,cv2.LINE_AA);ims.append(frame)
 v.release()
 (R/'Bench'/(key+'-ids.json')).write_text(json.dumps(ids.tolist()))
 for k in range(0,len(ims),12):
  sub=ims[k:k+12];grid=np.vstack([np.hstack(sub[j:j+3])for j in range(0,len(sub),3)])
  cv2.imwrite(str(R/'Review'/(key+'Blind'+str(1+k//12)+'.jpg')),grid,[1,94])
if __name__=='__main__':
 for k in ['Arcade','Lab']:make(k)
