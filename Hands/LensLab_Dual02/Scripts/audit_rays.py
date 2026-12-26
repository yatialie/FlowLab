"""Evaluation only. Triangles and camera rays are never inputs to hand reconstruction."""
from dual import OLD,np,POS
Q=OLD/"QA"
import struct
from scipy.spatial.transform import Rotation as Rot
cam2stage=np.array([[1.,0,0],[0,0,-1],[0,-1,0]])
def readgeo(k):
 with (Q/(k+'-intersect.bin')).open('rb')as f:
  nv,nf=struct.unpack('<II',f.read(8))
  v=np.fromfile(f,'<f4',3*nv).reshape(-1,3);t=np.fromfile(f,'<i4',3*nf).reshape(-1,3)
 rs=np.load(Q/(k+'-rays.npz'));origin=rs['origin'];x=rs['target']
 item=np.load(Q.parent/'Reference'/(k+'-points.npz'))['item']
 H=Rot.from_quat(item[:,3:]).as_matrix()
 return v[t].astype(float),origin,x,H
def maketree(tris):
 lo=tris.min(1);hi=tris.max(1);mid=(lo+hi)*.5
 def sub(ids):
  lb=lo[ids].min(0)-1e-7;ub=hi[ids].max(0)+1e-7
  if len(ids)<=36: return (lb,ub,ids,None,None)
  axis=np.ptp(mid[ids],axis=0).argmax()
  order=ids[np.argsort(mid[ids,axis])];split=len(ids)//2
  return (lb,ub,None,sub(order[:split]),sub(order[split:]))
 return sub(np.arange(len(tris)))
def dot(a,b):return np.einsum('ij,ij->i',a,b)
def intersects(tris,tree,org,target):
 direction=target-org;dist=np.linalg.norm(direction,axis=-1);direction/=dist[:,None]
 inverse=1/np.where(direction==0,1e-20,direction)
 ri=[];ti=[]
 def explore(tree,idx):
  lb,ub,ids,L,R=tree
  p=org[idx];di=inverse[idx];a=(lb-p)*di;b=(ub-p)*di
  il=np.maximum(0.,np.minimum(a,b).max(axis=1));ih=np.minimum(dist[idx]-.2,np.maximum(a,b).min(axis=1))
  idx=idx[il<=ih]
  if not idx.size:return
  if ids is not None:ri.append(np.repeat(idx,len(ids)));ti.append(np.tile(ids,len(idx)))
  else: explore(L,idx);explore(R,idx)
 explore(tree,np.arange(len(org)))
 result=np.zeros(len(org),dtype=bool)
 if not ri:return result
 i=np.concatenate(ri);j=np.concatenate(ti);d=direction[i];T=tris[j]
 e1=T[:,1]-T[:,0];e2=T[:,2]-T[:,0];s=org[i]-T[:,0];p=np.cross(d,e2);q=np.cross(s,e1)
 det=dot(e1,p);valid=np.abs(det)>1e-10;det[~valid]=1
 u=dot(s,p)/det;v=dot(d,q)/det;z=dot(e2,q)/det
 result[i[valid&(u>=0)&(v>=0)&(u+v<=1)&(z>=0)&(z<dist[i]-.2)]]=True
 return result
def view(points,pos,hfov=110.,focus=(0,0,50)):
 normal=lambda vec:vec/np.linalg.norm(vec)
 forward=normal(np.array(focus)-pos)
 right=normal(np.cross([0.,1.,0.],forward)) if abs(forward[1])<.999999 else np.array([1.,0,0]);down=np.cross(forward,right)
 xyz=(points-pos)@np.array([right,down,forward]).T
 slopes=np.tan(np.deg2rad(hfov/2))*np.array([1.,9/16])
 return (xyz[:,2]>1.5)&(np.abs(xyz[:,:2])<xyz[:,2:]*slopes).all(axis=1)

def groups(k,ref,mask,blocked):
 tris,org,target,H=readgeo(k)
 tree=maketree(tris)
 assert np.max(abs(target-org[:,None,None,:]-np.einsum('bhpi,bij->bhpj',ref@cam2stage,H)))<1e-5
 base=intersects(tris,tree,np.repeat(org,10,0),target[:,:,4::4].reshape(-1,3)).reshape(mask.shape)
 assert np.array_equal(base,blocked)
 assert np.array_equal(view(ref[:,:,4::4].reshape(-1,3),np.zeros(3)).reshape(mask.shape),mask)
 pos=np.array(POS,dtype=float)
 shifted=org+np.einsum('i,bij->bj',pos@cam2stage,H)
 visible=view(ref[:,:,4::4].reshape(-1,3),pos).reshape(mask.shape)
 obstruction=intersects(tris,tree,np.repeat(shifted,10,0),target[:,:,4::4].reshape(-1,3)).reshape(mask.shape)
 return mask&base,visible&~obstruction
