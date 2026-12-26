"""Wrist-relative retargeting from the earlier hand solver. Forearm is a display-only direction."""
from evidence import *
tr=lambda m:m.swapaxes(-1,-2)
mag=norm
def move(v,r):return np.einsum('nij,nj->ni',r,v)
def align(a,b):
 a=unit(a);b=unit(b);axis=np.cross(a,b);amp=np.linalg.norm(axis,axis=-1)
 angle=np.arctan2(amp,(a*b).sum(-1))
 rev=(amp<1.e-7)&(angle>2.)
 if rev.any():axis[rev]=np.cross(a[rev],np.eye(3)[np.argmin(np.abs(a[rev]),axis=1)])
 return Rot.from_rotvec(angle[:,None]*unit(axis)).as_matrix()
def frame(t):
 y=unit((t[:,9]+t[:,13])*.5-t[:,0]);x=unit(np.cross(y,t[:,5]-t[:,17]))
 return np.stack([x,y,np.cross(x,y)],2)

def rebind(k,mode):
 key=k+'-'+mode
 fit=J/key/'solution.npz';d=dict(np.load(fit))
 assert sha(fit)==load(J/key/'receipt.json')['solution']
 prediction=d['xyz'].astype(float);active=d['valid']
 elbow=np.broadcast_to(np.array([[[-.50,.80,-.30],[.50,.80,-.30]]]),(len(active),2,3))
 goal=prediction[:,:,:,[0,2,1]]*[1.,-1.,-1.]
 n=len(active);model=load(Q/'neutral.json');names=model['bones'];ix=names.index
 org=np.array(model['transforms'])
 rootRotation=np.diag([-1.,-1.,1.])
 origins=(org[:,:3]-org[ix('head'),:3])@rootRotation.T+[0,17,0]
 axes=rootRotation@Rot.from_quat(org[:,3:7]).as_matrix()
 p=np.repeat(origins[None],n,0);r=np.repeat(axes[None],n,0)
 unit0=np.repeat(np.eye(3)[None],n,0)
 records=[];digits=['thumb','index','middle','ring','pinky']
 for h,side in enumerate(('l','r')):
  bone=lambda tag:ix(tag+'_'+side)
  anchor=bone('hand');fore=bone('lowerarm');arm=bone('upperarm');W=goal[:,h,0]
  # Neutral frame with the same landmarks as the camera-space hand.
  pos0=np.zeros((n,21,3));pos0[:,0]=origins[anchor]
  for d,name in enumerate(digits):
   for m in range(3):pos0[:,1+d*4+m]=origins[bone(name+'_0'+str(m+1))]
  twist=frame(goal[:,h])@tr(frame(pos0))
  p[:,anchor]=W;r[:,anchor]=twist@axes[anchor]
  for d,name in enumerate(digits):
   base=1+d*4
   if d:
    t=bone(name+'_metacarpal')
    p[:,t]=W+twist@(origins[t]-origins[anchor])
    r[:,t]=twist@axes[t]
   delta=twist.copy()
   for j in range(3):
    idx=bone(name+'_0'+str(j+1));previous=anchor if not j else bone(name+'_0'+str(j))
    p[:,idx]=p[:,previous]+delta@(origins[idx]-origins[previous])
    if j<2:restRay=origins[bone(name+'_0'+str(j+2))]-origins[idx]
    else:restRay=axes[idx,:,0]*(1 if h==0 else -1)
    predictedRay=goal[:,h,base+j+1]-goal[:,h,base+j]
    delta=align(delta@restRay,predictedRay)@delta
    r[:,idx]=delta@axes[idx]
  # A constant forearm direction is used identically for all displays.
  p[:,fore]=W+unit(elbow[:,h])*mag(origins[anchor]-origins[fore])
  p[:,arm]=p[:,fore]+unit(origins[arm]-p[:,fore])*mag(origins[fore]-origins[arm])
  for first,last,baseDelta,name in [(fore,anchor,twist,'lowerarm'),(arm,fore,unit0,'upperarm')]:
   d0=origins[last]-origins[first]
   diff=align(baseDelta@d0,p[:,last]-p[:,first])@baseDelta
   r[:,first]=diff@axes[first]
   for a in [1,2]:
    part=bone(name+'_twist_0'+str(a));p[:,part]=p[:,first]+diff@(origins[part]-origins[first]);r[:,part]=diff@axes[part]
  missing=~active[:,h]
  for b,j in enumerate(names):
   if j.endswith('_'+side)and not j.startswith(('foot','ball','thigh','calf','ik_','clavicle')):
    p[missing,b]=origins[b]+np.array([0.,110.,-45.]);r[missing,b]=axes[b]
 # All operands for non-observations were initialized by the original solver. The parked limbs do not count.
 assert np.isfinite(r).all() and np.isfinite(p).all() and np.max(abs(np.linalg.det(r)-1))<.0001
 stream=np.concatenate([p,Rot.from_matrix(r.reshape(-1,3,3)).as_quat().reshape(n,len(names),4)],axis=2)
 blank=np.zeros((n,1,7));blank[:,:,6]=1

 binary=T/(key+'.src')
 with binary.open('wb')as out:
  out.write(struct.pack('<iiiif',1024,n,len(names),0,60.))
  for s in names:out.write(struct.pack('32s',s.encode('ascii')))
  out.write(np.concatenate([blank,stream],axis=1).astype('<f4').tobytes())
 np.savez_compressed(Q/(key+'-mapped.npz'),p=p,r=r,valid=active)
 save(E/(key+'-mapping.json'),dict(time=utc(),fit=sha(fit),neutral=sha(Q/'neutral.json'),mapped=sha(binary),forearmOnly='fixed visualization',code=sha(Path(__file__))))
 return binary
