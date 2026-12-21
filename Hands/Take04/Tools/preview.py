from surface_lib import *
import sys,ctypes as ct,cv2
rust=ct.CDLL(str(D/'shade.dll')).raster
rust.argtypes=[ct.c_int]*4+[ct.c_void_p]*6
rust.restype=None
def render(v,f,col,w,h,q):
 q=np.ascontiguousarray(q,'f');pos=np.ascontiguousarray(v,'f');face=np.ascontiguousarray(f,'i');col=np.ascontiguousarray(col,'f')
 out=np.zeros((h,w,3),'f')+[57,77,80];out=out.astype('f')
 depth=np.full((h,w),-1.e6,'f')
 rust(w,h,len(pos),len(face),q.ctypes.data,pos.ctypes.data,face.ctypes.data,col.ctypes.data,out.ctypes.data,depth.ctypes.data)
 return out[:,:,::-1].clip(0,255).astype('uint8')
def matrix(eye,at):
 d=unit(at-eye);r=unit(np.cross(d,[0,0,1.]));return np.stack([r,np.cross(r,d),-d],-1)
def project(z,mode,w,h):
 if mode=='reference':
  p=z@input0['C'].T
  image=p[...,:2]*np.array([1.,-1])*input0['foc']/(input0['dist']-p[...,2:])+input0['princip']
  return np.c_[(image-[305,207])*w/686,p[...,2]]
 eye=np.array([0.,-35.,43.]);at=np.array([0.,-.75,1.2]);angle=49.
 if mode=='side':eye=np.array([-29.,24.,7.1]);at=np.array([1.,-2.,3.95]);angle=49.
 if mode=='rear':eye=np.array([14.,33.,12.]);at=np.array([.8,0.,3.4]);angle=54.
 if mode=='low':eye=np.array([5.,-39.,8.4]);at=np.array([0.,0.,3.6]);angle=52.
 if mode=='close':eye=np.array([-5.,-14.,26.]);at=np.array([0.,0.,3.]);angle=42.
 v=(z-eye)@matrix(eye,at)
 return np.c_[v[:,:2]*np.array([1.,-1.])*(.5*w/np.tan(np.deg2rad(angle*.5)))/(-v[:,2:])+[w/2,h/2],v[:,2]]
t,face=create_sheet(24);allf=np.vstack((ft,ft[:,::-1]+len(v),face+2*len(v)))
colors=get_colors()
papercol=np.tile([99,158,134],(len(t),1))
papercol[(t[:,0]==0)|(t[:,1]==0)|(abs(t[:,0]+t[:,1]-S)<.01)]=[238,208,101]
col=np.vstack((colors,colors,papercol))
def shot(data,i,mode,w=540):
 h=int(w*.72 if mode=='reference' else w*.5625)
 verts=np.vstack((skinned(data,i,0),skinned(data,i,1),Rpaper(i,t)))
 return render(verts,allf,col,w,h,project(verts,mode,w,h))
if __name__=='__main__':
 name,mode,cols,width=sys.argv[1:5];ids=list(map(int,sys.argv[5:]))
 cols=int(cols);width=int(width)
 data=dict(np.load(D/(name+'.npz')))
 src=np.load(D/'source.npy',mmap_mode='r')
 cams=np.load(D/'cameras.npy');shots=[]
 for f in ids:
  im=shot(data,f-422,mode,width)
  cv2.putText(im,str(f),(15,25),0,.6,(215,230,244),1,cv2.LINE_AA)
  if mode=='reference':
   mat=np.linalg.inv(cams[f-422])
   mat[:2,2]+=mat[:2,:2]@[280,180]-np.array([305,207]);mat[:2]*=width/686
   other=cv2.warpAffine(src[f-422],mat[:2],(width,len(im)))
   im=np.hstack([other,im])
  shots.append(im)
 while len(shots)%cols:shots.append(np.zeros_like(shots[0]))
 cv2.imwrite(str(L/'Review'/(name+'-'+mode+'.jpg')),np.vstack([np.hstack(shots[x:x+cols]) for x in range(0,len(shots),cols)]),[1,96])