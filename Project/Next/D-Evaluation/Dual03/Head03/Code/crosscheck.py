"""Held-out RGB optical check of timestamp, depth and camera conventions on phone data. Never feed into the fit."""
from dual import *
import csv
def test(k):
 src=L/'Recordings'/k;od=dict(np.load(src/'timing.npz'));depth=dict(np.load(src/'depth.npz'))
 d=depth['z'];q=depth['conf'];t=od['time'];K=od['K'];R=od['R'];c=od['center']
 cap=cv2.VideoCapture(str(src/load(src/'source.json')['inputFile']),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
 spans=max(1,int(np.rint(.10/np.median(np.diff(t)))))
 picked=[];pairs=[]
 for j in range(len(t)):
  if j%spans!=0:assert cap.grab();continue
  ok,im=cap.read();assert ok
  b=cv2.cvtColor(cv2.resize(im,(960,720),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
  if j:
   i=j-spans
   # Check the upper half (usually background). Forward/backward image consistency is independent of pose.
   u=cv2.goodFeaturesToTrack(a[:360],maxCorners=200,qualityLevel=.012,minDistance=12)
   if u is not None:
    u=u.reshape(-1,2)
    v,m,e=cv2.calcOpticalFlowPyrLK(a,b,u,None)
    ret,back,_=cv2.calcOpticalFlowPyrLK(b,a,v,None)
    valid=(m.ravel()>0)&(back.ravel()>0)&(np.linalg.norm(ret-u,axis=1)<1.)&(e.ravel()<20)
    u=u[valid]*2+.5;v=v[valid]*2+.5
    ix=np.floor((u+.5)*[256/1920,192/1440]).astype(int)
    z=d[i,ix[:,1],ix[:,0]]/10
    good=(q[i,ix[:,1],ix[:,0]]>0)&(z>=25)&(z<350)
    if good.sum()>=8:
     u=u[good];v=v[good];z=z[good]
     X=np.column_stack([u,np.ones(len(u))])@np.linalg.inv(K[i]).T*z[:,None]
     Y=(X@R[i].T+c[i]-c[j])@R[j]@K[j].T
     pred=Y[:,:2]/Y[:,2:]
     errors=np.stack([np.linalg.norm(v-u,axis=1),np.linalg.norm(v-pred,axis=1)],axis=1)
     pairs.append([i,j,len(u),*np.median(errors,axis=0)])
     picked.append(errors)
  a=b
 cap.release()
 if not picked:return
 result=np.vstack(picked)
 obj=dict(points=len(result),pairs=len(pairs),frameStride=spans,median=np.median(result,axis=0).tolist(),p90=np.percentile(result,90,axis=0).tolist())
 print(k,obj,flush=True);save(E/(k+'-flow.json'),obj)
 with (E/(k+'-flow.csv')).open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerow(['frame0','frame1','n','fixed_px','arkit_depth_px']);w.writerows(pairs)
if __name__=='__main__':
 for k in sys.argv[1:]:test(k)

