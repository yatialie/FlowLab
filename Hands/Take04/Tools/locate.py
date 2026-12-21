import numpy as np,cv2,sys
from pathlib import Path
L=Path(__file__).resolve().parents[1];D=L/'Build'
src=np.load(D/'source.npy',mmap_mode='r')
def annotate(num):
 im=src[num-422].copy();u=im.copy()
 for x in range(320,1021,40):
  cv2.line(u,(x-280,0),(x-280,len(im)),(10,100,255),1)
  for y in [42,282,482]:cv2.putText(im,str(x),(x-291,y),0,.37,(255,105,0),1,cv2.LINE_AA)
 for y in range(200,721,40):
  cv2.line(u,(0,y-180),(im.shape[1],y-180),(10,100,255),1)
  for x in [390,810,915]:cv2.putText(im,str(y),(x-280,y-182),0,.39,(230,90,20),1,cv2.LINE_AA)
 im=cv2.addWeighted(im,.75,u,.25,0)
 cv2.putText(im,str(num),(37,135),0,.7,(50,70,230),2)
 return im[0:524,40:660]
if __name__=='__main__':
 nums=[int(k) for k in sys.argv[1:]]
 out=np.vstack([np.hstack(list(map(annotate,nums[i:i+2]))) for i in range(0,len(nums),2)])
 cv2.imwrite(str(L/'Review'/'grid.jpg'),out,[1,96])
if not sys.argv[1:]:
 for pt in [(615,497),(598,530),(644,510),(664,458),(716,546),(520,440),(811,450),(615,292)]:
  sample=src[67,pt[1]-185:pt[1]-175,pt[0]-285:pt[0]-275]
  print(pt,sample.mean((0,1)),sample.std((0,1)))
