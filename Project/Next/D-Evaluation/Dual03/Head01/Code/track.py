"""Head01 image-based extrinsics. All transforms T_dest_source multiply column vectors.
U: A<-wall. V: B<-crown. X: crown<-A. Y: B<-wall.  V X = Y inv(U).
Fit only on the distinct initialization images, never on evaluated images or UE poses.
"""
from detect_tags import *
from scipy.optimize import least_squares
from scipy.spatial.transform import Slerp
def camera(w):
 return np.array([[kf(w),0,w/2-.5],[0,kf(w),w*9/32-.5],[0,0,1.]])
def pose(R,t):
 h=np.eye(4);h[:3,:3]=R;h[:3,3]=np.ravel(t)
 return h
def unpack(p):
 return pose(Rot.from_rotvec(p[:3]).as_matrix(),p[3:6])
def pack(x):return np.r_[Rot.from_matrix(x[:3,:3]).as_rotvec(),x[:3,3]]
def inv(x):
 m=x[:3,:3].T
 return pose(m,-m@x[:3,3])
def project(K,h,xyz):
 q=(xyz@h[:3,:3].T+h[:3,3])@K.T
 return q[:,:2]/q[:,2:]
def mismatch(a,b):
 return np.linalg.norm(a[:3,3]-b[:3,3])*10,np.degrees(Rot.from_matrix(a[:3,:3].T@b[:3,:3]).magnitude())
def solve_frame(row,cam,w,front=False):
 table=geometry['room' if cam=='A' else 'cap']
 keys=[j for j in row if not front or j=='21']
 if len(keys)<(1 if front else 2):return None
 xyz=np.vstack([table[j] for j in keys]);uv=np.vstack([row[j]for j in keys])
 if cam=='A' and np.linalg.norm(np.ptp(xyz,axis=0))<36:return None
 K=camera(w)
 try:
  flag=cv2.SOLVEPNP_ITERATIVE if not front else cv2.SOLVEPNP_IPPE
  ok,r,t=cv2.solvePnP(xyz,uv,K,None,flags=flag)
  if not ok:return None
  r,t=cv2.solvePnPRefineLM(xyz,uv,K,None,r,t)
 except cv2.error:return None
 h=unpack(np.r_[r.ravel(),t.ravel()])
 if ((xyz@h[:3,:3].T+h[:3,3])[:,2]<10).any():return None
 rms=float(np.sqrt(np.mean(np.sum((project(K,h,xyz)-uv)**2,axis=1))))
 if not np.isfinite(rms) or rms>max(1.6,2.4*w/3840):return None
 return h,xyz,uv,rms
def register(w):
 K=camera(w)
 aa,bb=[read('Setup',c,w) for c in 'AB']
 pairs=[]
 for i,(a,b) in enumerate(zip(aa,bb)):
  u=solve_frame(a,'A',w);v=solve_frame(b,'B',w)
  if u and v:pairs.append((i,u,v))
 assert len(pairs)>=8,'Insufficient co-observed initialization poses'
 def parts(xs):return [np.ascontiguousarray(x[:3,:3])for x in xs],[x[:3,3:].copy() for x in xs]
 # Robot-world and hand-eye initialization, refined directly against B corner pixels.
 a=[v[0]for i,u,v in pairs];b=[inv(u[0])for i,u,v in pairs]
 rx,tx,ry,ty=cv2.calibrateRobotWorldHandEye(*parts(a),*parts(b))
 init=np.r_[pack(pose(rx,tx)),pack(pose(ry,ty))]
 def cost(p):
  y=unpack(p[6:]);m=inv(unpack(p[:6]))
  return np.concatenate([(project(K,y@f@m,v[1])-v[2]).ravel() for f,(_,u,v)in zip(b,pairs)])
 out=least_squares(cost,init,loss='soft_l1',f_scale=.8,max_nfev=120)
 assert out.success and np.isfinite(out.x).all()
 x,y=unpack(out.x[:6]),unpack(out.x[6:])
 fit=dict(used=[i for i,_,_ in pairs],total=len(aa),X=x.tolist(),Y=y.tolist(),
          B_rms=float(np.mean(np.sum(cost(out.x).reshape(-1,2)**2,axis=1))**.5),
          setup=[sha(J/f'Setup-{cam}-{w}-pixels.json')for cam in 'AB'],intrinsic=K.tolist(),solver=sha(Path(__file__)))
 print('setup',w,len(pairs),fit['B_rms'],'X',np.round(pack(x),4),'Y',np.round(pack(y),4))
 return x,y,fit
def intervals(ok):
 return np.flatnonzero(np.diff(np.r_[0,np.asarray(ok,dtype=int),0])).reshape(-1,2)
def interpolate(h,state,reason,limit=4):
 z=h.copy();s=state.copy()
 for left,right in intervals(state==0):
  if left==0 or right==len(h) or right-left>limit or 'conflict' in reason[left:right]:continue
  a=h[left-1];b=h[right];mm,deg=mismatch(a,b)
  if mm>35 or deg>10:continue
  t=np.arange(1,right-left+1)/(right-left+1)
  r=Slerp([0,1],Rot.from_matrix(np.stack([a[:3,:3],b[:3,:3]])))(t).as_matrix()
  for j,w in enumerate(t):
   z[left+j]=pose(r[j],a[:3,3]*(1-w)+b[:3,3]*w);s[left+j]=1
 return z,s
def track(k,w,x,y):
 aa,bb=[read(k,c,w) for c in 'AB'];n=len(aa)
 assert len(bb)==n
 d={name:np.full((n,4,4),np.nan) for name in ['wall','cap','one','direct']}
 d['counts']=np.array([[len(a),len(b)]for a,b in zip(aa,bb)],int)
 d['rms']=np.full((n,2),np.nan)
 d['agree']=np.full((n,2),np.nan)
 s=np.zeros(n,int);reason=[]
 for i,(a,b) in enumerate(zip(aa,bb)):
  u=solve_frame(a,'A',w);v=solve_frame(b,'B',w);single=solve_frame(b,'B',w,True)
  if single:d['one'][i]=single[0]@x
  if u:d['wall'][i]=y@inv(u[0]);d['rms'][i,0]=u[3]
  if v:d['cap'][i]=v[0]@x;d['rms'][i,1]=v[3]
  # Prioritize the wider target when both pass. Accept the other independently in outages.
  if u and v:
   mm,deg=mismatch(d['wall'][i],d['cap'][i]);d['agree'][i]=[mm,deg]
   if mm>20 or deg>3:
    reason.append('conflict');continue
   s[i]=4;d['direct'][i]=d['wall'][i];reason.append('crosschecked')
  elif u:
   s[i]=3;d['direct'][i]=d['wall'][i];reason.append('wall')
  elif v:
   s[i]=2;d['direct'][i]=d['cap'][i];reason.append('cap')
  else:reason.append('no_reliable_target')
 d['hybrid'],d['status']=interpolate(d['direct'],s,reason)
 d['reason']=np.array(reason)
 assert s[0]>0,'No initial alignment for the static control'
 d['static']=np.repeat(d['direct'][:1],n,0)
 for i in (-4,-2,-1,1,2,4):
  h=np.full_like(d['hybrid'],np.nan)
  inds=np.arange(n);ok=(inds+i>=0)&(inds+i<n)
  h[ok]=d['hybrid'][inds[ok]+i]
  d['delay%+d'%i]=h
 return d
def main():
 for w in (3840,1920):
  x,y,spec=register(w)
  for k in sys.argv[1:] or SCENES[1:]:
   d=track(k,w,x,y)
   f=E/f'{k}-{w}-calibration.npz'
   np.savez_compressed(f,**d)
   rec=dict(registration=spec,test=[sha(J/f'{k}-{cam}-{w}-pixels.json')for cam in 'AB'],output=sha(f))
   save(f.with_suffix('.json'),rec)
   print(w,k,'state 0-4',np.bincount(d['status'],minlength=5),'valid',[(tag,int(np.isfinite(d[tag][:,0,0]).sum()))for tag in ('one','wall','cap','direct','hybrid')])
if __name__=='__main__':main()

