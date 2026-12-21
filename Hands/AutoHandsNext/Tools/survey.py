"""Local input audit: ensure full length decoding, frames at even spacing."""
import cv2,sys,numpy as np
from pathlib import Path
L=Path(__file__).resolve().parents[1]
for arg in sys.argv[1:]:
 path=Path(arg) if Path(arg).is_file() else L/'Data'/(arg+'.mp4')
 cap=cv2.VideoCapture(str(path));n=int(cap.get(7));fps=cap.get(5)
 target=np.linspace(0,n-1,12).round().astype(int);ims=[]
 for j in target:
  cap.set(1,int(j));ok,im=cap.read();assert ok
  im=cv2.resize(im,(416,234),interpolation=cv2.INTER_AREA)
  cv2.putText(im,f'{j:05d}  {j/fps:.2f} s',(8,21),0,.45,(0,0,0),3,cv2.LINE_AA)
  cv2.putText(im,f'{j:05d}  {j/fps:.2f} s',(8,21),0,.45,(245,245,245),1,cv2.LINE_AA)
  ims.append(im)
 cv2.imwrite(str(L/'Review'/(path.stem+'.jpg')),np.vstack([np.hstack(ims[i:i+3]) for i in range(0,len(ims),3)]))
 print(path,n,n/fps)
 cap.release()