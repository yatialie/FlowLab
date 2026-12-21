"""Optional automatic visibility probe for hard shadow recordings. Detector inputs only."""
import sys,cv2,numpy as np,json,time
from pathlib import Path
from stages import R
def describe(src):
 cap=cv2.VideoCapture(str(src));assert cap.isOpened();n=int(cap.get(7));cv2.setNumThreads(2)
 arr=[]
 for i in np.unique(np.linspace(0,n-1,27).round().astype(int)):
  cap.set(1,int(i));valid,im=cap.read()
  if not valid:continue
  g=cv2.cvtColor(cv2.resize(im,(160,90),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
  arr.append([np.median(g),np.mean(g<50),np.percentile(g,90)])
 cap.release()
 a=np.asarray(arr)
 mu=float(np.median(a[:,0]));ratio=float(np.mean(a[:,1]));high=float(np.mean(a[:,2]))
 # A game or head-camera frame that is intrinsically dark can hide the boundary
 # of a glove. Only add a second exposure if it affects a majority of the clip.
 return dict(median=mu,shadowFraction=ratio,high=high,use_rescue=bool(mu<59 and ratio>.48))
if __name__=='__main__':
 for k in sys.argv[1:]:
  v=R/'Data'/(k+'.mp4')
  if not v.exists():v=R/'Bench/unseen'/(k+'.mp4')
  q=describe(v);print(k,q,flush=True)
  (R/'Check'/(k+'-exposure.json')).write_text(json.dumps(q,indent=2))