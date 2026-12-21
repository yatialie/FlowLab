"""Review the original submitted PC gameplay only. Choices and marks never enter the solver."""
import cv2,sys,numpy as np
from stages import R
from record import probe
from pathlib import Path
def survey(src,out,start,dt,number,w=300,cols=5,rows=7):
 src=Path(src);w=int(w);cols=int(cols);rows=int(rows)
 player=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);cv2.setNumThreads(2)
 pages=rows*cols;moments=float(start)+np.arange(int(number))*float(dt)
 count=0;ids=[];fps=player.get(5)
 i=-1;imgs=[]
 for t in moments:
  frame=int(round(t*fps))
  if frame>i+180:
   player.set(0,1000*t);i=frame-1
  while i+1<frame:
   if not player.grab():raise EOFError
   i+=1
  ok,img=player.read();assert ok;i+=1
  p=cv2.resize(img,(w,round(w*9/16)),interpolation=cv2.INTER_AREA)
  b=np.zeros((p.shape[0]+20,w,3),np.uint8);b[:len(p)]=p
  cv2.putText(b,f'{count+1:02}    t={t:6.2f}   {int(t//60):02}:{t%60:05.2f}',(5,len(b)-6),0,.43,(224,237,246),1,cv2.LINE_AA)
  imgs.append(b);count+=1
  if len(imgs)==pages or count==len(moments):
   while len(imgs)%cols:imgs.append(np.zeros_like(imgs[0]))
   name=R/'Review'/(out+'-'+str((count-1)//pages)+'.jpg')
   cv2.imwrite(str(name),np.vstack([np.hstack(imgs[k:k+cols])for k in range(0,len(imgs),cols)]),[cv2.IMWRITE_JPEG_QUALITY,94])
   print('SOURCE PAGE',name,flush=True);imgs=[]
 player.release()
if __name__=='__main__':survey(*sys.argv[1:])
