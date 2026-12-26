"""Use multi-page poses to correct slow AR drift in camera space rather than letting a single marker dominate."""
from wall import *
def fuse(od,rows,K):
 p=np.stack([pose(r,c)for r,c in zip(od['R'],od['center'])])
 u=[pnp(r,kk)for r,kk in zip(rows,K)]
 anchors=[j for j,(z,m) in enumerate(zip(u,rows))if z is not None and len(set((int(t)-31)//2 for t in m))==2]
 if len(anchors)<3:raise ValueError('Need several clean views spanning both A4 pages')
 relative=np.array([p[j]@u[j]for j in anchors])
 # Smooth correction in the tracking frame. Do not extrapolate a positional trend beyond observed anchors.
 v=relative[:,:3,3];r=Rot.from_matrix(relative[:,:3,:3])
 mean=r.mean()
 bad=(np.linalg.norm(v-np.median(v,0),axis=1)>10)|((mean.inv()*r).magnitude()>np.deg2rad(6))
 if (~bad).sum()<3:raise ValueError('Unstable two-panel registration')
 samples=od['time'][anchors];result=[];ages=[]
 for stamp,m,row,kk in zip(od['time'],p,rows,K):
  dt=abs(samples-stamp);age=float(dt[~bad].min())
  ages.append(age)
  weights=np.exp(-np.clip((dt/.26)**2,0,50)*.5)*(~bad)
  weights/=weights.sum()
  moving=pose(r.mean(weights=weights).as_matrix(),weights@v)
  initial=np.linalg.inv(m)@moving
  if row:
   x,y=points(row);a=pack(initial);orig=np.linalg.inv(initial)[:3,3]
   def fun(par):
    z=unpack(par)
    return np.r_[(project(z,x,kk)-y).ravel(),Rot.from_matrix(z[:3,:3]@initial[:3,:3].T).as_rotvec()/.0025,(np.linalg.inv(z)[:3,3]-orig)/.18]
   fit=least_squares(fun,a,loss='soft_l1',f_scale=1.5,max_nfev=15)
   if np.median(abs(fit.fun[:-6]))<3:initial=unpack(fit.x)
  result.append(initial)
 return np.stack(result),np.array(ages),np.array(anchors)[~bad]
def run_anchors(k):
 rows=load(J/(k+'-A-pixels.json'))['rows']
 for level in ['ideal','base','stress']:
  z=np.load(E/f'{k}-{level}-calib.npz')
  od=np.load(L/'Recordings'/k/(level+'.npz'))
  h,age,ind=fuse(od,rows,od['K'])
  out=dict(Aligned=z['B']@np.linalg.inv(h),Wall=z['Wall'],AR=z['AR'],Corrected=z['Corrected'],ages=age,anchors=ind,nA=z['nA'],nB=z['nB'])
  np.savez_compressed(E/f'{k}-{level}-poses.npz',**out)
  print(k,level,len(ind),'poses supporting anchor, max seconds from support',age.max(),flush=True)
if __name__=='__main__':
 for k in SCENES:run_anchors(k)

