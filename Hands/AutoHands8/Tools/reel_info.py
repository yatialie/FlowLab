from pathlib import Path
import sys,cv2,numpy as np,subprocess as sp,json
R=Path(__file__).resolve().parents[1];D=R/'Data'
def survey(name,lo,hi,k):
 p=D/(name+'.mkv')
 # Keyframes at recorded timestamps. Extract at decoder PTS, not filename frame numbers.
 v=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,5])
 if lo>0:v.set(cv2.CAP_PROP_POS_MSEC,lo*1000)
 ims=[];target=np.linspace(lo,hi,k);used=0
 while used<len(target):
  if not v.grab():break
  t=v.get(cv2.CAP_PROP_POS_MSEC)*.001
  if t+1e-4<target[used]:continue
  ok,im=v.retrieve()
  if not ok:break
  im=cv2.resize(im,(346,194),interpolation=cv2.INTER_AREA)
  cv2.putText(im,'%.2fs'%t,(10,19),0,.51,(0,0,0),3,cv2.LINE_AA);cv2.putText(im,'%.2fs'%t,(10,19),0,.51,(255,255,255),1,cv2.LINE_AA)
  ims.append(im);used+=1
  if used%8==0:print('dots',used,t)
 v.release()
 if ims:
  while len(ims)%4:ims.append(np.zeros_like(ims[0]))
  cv2.imwrite(str(R/'Review'/('reel%d.jpg'%lo)),np.vstack([np.hstack(ims[i:i+4])for i in range(0,len(ims),4)]))
 print('sample count',used)
survey(sys.argv[1],*map(int,sys.argv[2:]))