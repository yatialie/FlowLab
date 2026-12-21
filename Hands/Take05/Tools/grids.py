import cv2,numpy as np,sys
from pathlib import Path
L=Path(__file__).resolve().parents[1];D=L/'Build'
src=np.memmap(D/'pixels.dat',dtype='uint8',mode='r',shape=(181,1122,1440,3))
def draw(f):
 im=src[f].copy();b=im.copy()
 for x in range(300,1281,50):
  cv2.line(b,(x,20),(x,940),(0,84,250),1)
  if x%100==0:
   for y in [165,475,825]:cv2.putText(im,str(x),(x-17,y),0,.56,(206,44,5),1,cv2.LINE_AA)
 for y in range(50,960,50):
  cv2.line(b,(220,y),(1300,y),(0,88,245),1)
  if not y%100:
   for x in [345,665,1045,1215]:cv2.putText(im,str(y),(x,y-6),0,.57,(192,60,18),1,cv2.LINE_AA)
 im=cv2.addWeighted(im,.74,b,.26,0)
 cv2.putText(im,str(f),(360,305),0,1.,(25,50,211),3,cv2.LINE_AA)
 return cv2.resize(im[50:950,300:1300],(600,540),interpolation=cv2.INTER_AREA)
if __name__=='__main__':
 imgs=[draw(int(f))for f in sys.argv[1:]]
 cv2.imwrite(str(L/'Review'/'grid.jpg'),np.vstack([np.hstack(imgs[i:i+2]) for i in range(0,len(imgs),2)]),[1,96])