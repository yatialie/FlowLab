from pathlib import Path
from stages import R
import numpy as np,sys,cv2
def sheet(src,out,ids,cols=4,w=340,rate=0,base=None):
 if not isinstance(src,Path):src=Path(src)
 cv2.setNumThreads(2);frames=[];h=int(round(w*9/16))
 if src.is_file():v=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3]);fps=v.get(5)
 for i in ids:
  if src.is_dir():z=cv2.imread(str(src/f'{i:06d}.jpg'))
  else:
   j=int(i*fps+.5) if rate else i
   v.set(1,j);ok,z=v.read()
   if not ok:continue
  if z is None:continue
  pic=cv2.resize(z,(w,h),interpolation=cv2.INTER_AREA)
  if base is not None:
   d=np.load(base);u=d['uv'][i]
   for q,color in zip(u,[(0,225,255),(100,244,0)]):
    for x,y in q:
     if np.isfinite(x+y):cv2.circle(pic,(int(x*w/z.shape[1]),int(y*h/z.shape[0])),2,color,-1)
  a=np.zeros((h+16,w,3),np.uint8);a[:h]=pic
  cv2.putText(a,str(i),(10,h+13),0,.46,(200,210,210),1,cv2.LINE_AA);frames.append(a)
 if not frames:return
 while len(frames)%cols:frames.append(np.zeros_like(a))
 cv2.imwrite(str(R/'Review'/(out+'.jpg')),np.vstack([np.hstack(frames[i:i+cols])for i in range(0,len(frames),cols)]),[1,92])
if __name__=='__main__':
 s,o,v=sys.argv[1:4];m=sys.argv[4:];sheet(Path(s),o,[int(x)for x in v.split(',')],int(m[0])if m else 4,int(m[1])if len(m)>1 else 340,int(m[2])if len(m)>2 else 0,m[3]if len(m)>3 else None)