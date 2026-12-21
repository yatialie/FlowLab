"""Sparse local photon frames for choosing a continuous source range before inference."""
from pathlib import Path
import sys,cv2,numpy as np
R=Path(__file__).resolve().parents[1];D=R/'Data'
def sheet(p,start,end,count,cols=5,width=302):
 v=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
 assert v.isOpened()
 print(p,v.get(3),v.get(4),v.get(5),v.get(7))
 ims=[];cv2.setNumThreads(1)
 for j in np.linspace(start,end,count):
  v.set(cv2.CAP_PROP_POS_MSEC,j*1000.)
  ok,im=v.read()
  if not ok:break
  t=v.get(cv2.CAP_PROP_POS_MSEC)/1000
  out=cv2.resize(im,(width,round(width*9/16)),interpolation=cv2.INTER_AREA)
  for col,size in [((0,0,0),3),((254,245,232),1)]:cv2.putText(out,str(round(t,1)),(8,18),0,.49,col,size,cv2.LINE_AA)
  ims.append(out)
 v.release()
 if len(ims):
  print('Seen',len(ims))
  while len(ims)%cols:ims.append(np.zeros_like(ims[0]))
  cv2.imwrite(str(R/'Review'/(p.stem+str(start)+'.jpg')),np.vstack([np.hstack(ims[i:i+cols])for i in range(0,len(ims),cols)]))
if __name__=='__main__':sheet(D/sys.argv[1],*[int(x) for x in sys.argv[2:]])