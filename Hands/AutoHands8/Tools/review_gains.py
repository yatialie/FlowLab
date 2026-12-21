from pathlib import Path
from stages import R
from fusion import intervals,norm
import cv2,sys,numpy as np,json
def profile(k,folder,cap=15):
 d=dict(np.load(folder/'Calibrated/fusion.npz'));v=np.load(folder/'observations.npz')['valid']
 y=d['valid'];added=y&~v;segments=[]
 for h in (0,1):
  for a,b in intervals(added[:,h],d['cuts']):
   segments.append((b-a,a,b,h))
 segs=sorted(sorted(segments,reverse=True)[:cap],key=lambda rec:rec[1]);pics=[]
 video=cv2.VideoCapture(str(R/'Data'/(k+'.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 if not segs:return
 for length,a,b,h in segs:
  i=(a+b-1)//2;video.set(1,i);ok,im=video.read();assert ok
  src=cv2.resize(im,(368,207),interpolation=cv2.INTER_AREA);s=d['uv'][i,h]*np.array([368,207])/d['size']
  for j in range(1,21):
   pa=0 if j%4==1 else j-1
   cv2.line(src,tuple(s[j].astype('i')),tuple(s[pa].astype('i')),(19,222,230) if h==0 else(245,205,25),1,cv2.LINE_AA)
  tp='F' if d.get('optical_extension',y*0)[i,h]else 'T' if not d['obs'][i,h] else 'S'
  img=np.zeros((226,368,3),'u1');img[:207]=src
  cv2.putText(img,f"{a}-{b-1}  {'LR'[h]} / {tp}   {i/d['fps']:.2f}s",(9,221),0,.45,(202,199,183),1,cv2.LINE_AA);pics.append(img)
 video.release()
 while len(pics)%3:pics.append(np.zeros_like(pics[0]))
 cv2.imwrite(str(R/'Review'/(k+'-gains.jpg')),np.vstack([np.hstack(pics[j:j+3])for j in range(0,len(pics),3)]),[1,95])
 print(k,'n',len(segments),'sum',sum(s[0]for s in segments),'longest',segs)
if __name__=='__main__':profile(sys.argv[1],Path(sys.argv[2]))