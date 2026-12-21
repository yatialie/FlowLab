"""Re-apply measured wrist position, palm frame and digit directions to the UE neutral skeleton.
No animated reference motion or source key data is read here. Working space is UE stage cm.
"""
from lab import *
from runtime_pose8 import fk
from fusion import unit
import copy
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
def rebind(key):
 case=D/'Cases'/key;active=np.load(case/'Hands.npz')['valid']
 prediction=fk(case/'UE-pose.bin')
 data=np.fromfile(case/'UE-pose.bin',dtype=np.dtype([('frame','i4'),('poses','f4',(2,33,7))]))
 # UE component rotations include the Y reflection on the forearm rest axis.
 elbow=Rot.from_quat(data['poses'][:,::-1,1,3:].reshape(-1,4)).as_matrix().reshape(len(active),2,3,3)[:,:,:,1]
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
  # The sleeve is visualization only. Its axis comes from the measured UE forearm.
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
 binary=Q/(key+'-same.src')
 with binary.open('wb')as out:
  out.write(struct.pack('<iiiif',1024,n,len(names),0,60.))
  for s in names:out.write(struct.pack('32s',s.encode('ascii')))
  out.write(np.concatenate([blank,stream],axis=1).astype('<f4').tobytes())
 np.savez_compressed(Q/(key+'-mapped.npz'),p=p,r=r,valid=active)
 store(E/(key+'-mapping.json'),dict(time=now(),source=sha(case/'UE-pose.bin'),neutral=sha(Q/'neutral.json'),mapped=sha(binary),policy='Only the recovered camera-space wrist, recovered hand orientation, finger ray directions and forearm direction were transferred. Base positions retained in the neutral UE wrist frame. No moving original references, refit or per-frame scale. Hidden limbs parked outside the frustum. No prop on recovered hand.'))
 return binary
def play(key,f,w=2560):
 item=rebind(key)
 label='Aligned'+key;dest=B/label
 n=len(np.load(Q/(key+'-mapped.npz'))['valid']);log=L/'Logs'/(label+'.ue.log')
 if not(dest/'poses.bin').exists():
  args=[UE,Proj,'-game','-NativeArms','-Matte','-NoItem',f'-LensTrack={item}',f'-HFOV={f}','-ReviewFrames',f'-ReviewRoot={B}','-ReviewGroup='+label,'-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK','-FPS=60','-BENCHMARKSECONDS=120','-RenderOffscreen','-ForceRes',f'-ResX={w}',f'-ResY={w*9//16}','-windowed','-NoSplash','-NoScreenMessages','-nosound','-NoLiveCoding','-NoTextureStreaming','-unattended','-NoErrorReport','-nop4','-ModelContextProtocolPort=8981',f'-abslog={log}']
  execute(args,UE.parent)
 names=load(Q/'neutral.json')['bones'];idx=[names.index(s) for row in components(None)for s in row]
 measured=np.fromfile(dest/'poses.bin',dtype=np.dtype([('frame','i4'),('poses','f4',(len(names),7))]))
 assert np.array_equal(measured['frame'],np.arange(n))and len(list(dest.glob('*.jpg')))==n
 assert cv2.imread(str(dest/'000000.jpg')).shape[:2]==(w*9//16,w)
 pos=measured['poses'][:,idx,:3];q=Rot.from_quat(measured['poses'][:,idx,3:].reshape(-1,4)).as_matrix().reshape(n,32,3,3)
 cand=np.load(Q/(key+'-mapped.npz'));pk=float(mag(pos-cand['p'][:,idx]).max()*10)
 deg=float(np.rad2deg(Rot.from_matrix((tr(q)@cand['r'][:,idx]).reshape(-1,3,3)).magnitude()).max())
 print('REBOUND',key,pk,deg,flush=True)
 assert pk<.01 and deg<.01
 store(dest/'complete.json',dict(peakMm=pk,peakDeg=deg,frames=n,mask=sha(D/'Cases'/key/'Hands.npz'),file=sha(dest/'poses.bin'),input=sha(item)))
 return dest
if __name__=='__main__':
 for name in sys.argv[1:]:
  f=next(v for v in FOVS if name.endswith(str(v)))
  play(name,f)
