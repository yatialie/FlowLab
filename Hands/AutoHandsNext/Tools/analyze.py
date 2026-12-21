from score import *
from scipy.spatial.transform import Rotation as R
def unit(v):return v/norm(v).clip(1.e-7)[...,None]
def basis(a):
 b=a-a[:,:,:1];y=unit((b[:,:,9]+b[:,:,13])*.5);x=unit(np.cross(y,b[:,:,5]-b[:,:,17]));x[:,0]*=-1
 return np.stack([x,y,np.cross(x,y)*np.array([-1.,1.])[None,:,None]],-1)
np.set_printoptions(precision=2,suppress=True)
name=sys.argv[1];root=ROOT/'Runs'/name
T,U,obs,has,sc,d=read(root/(sys.argv[2]+'.npz'));P,uv,C,K=target(ROOT/'Bench'/(name+'.hdf5'))
good=((C[:,:,0]>.9)&(C[:,:,4]>.5)&(C[:,:,8]>.5))&has
A=basis(T);B=basis(P)
q=(T-T[:,:,:1])@A;p=(P-P[:,:,:1])@A
print('n=',good.sum(),'offsets in mm in palm frame(man->device)')
print(np.c_[np.median(q[good],0)*1000,np.median(p[good]-q[good],0)*1000,np.median(abs(p[good]-q[good]),0)*1000].round(1))
print('distance absolute',np.percentile((P-T)[good][:,0]*1000,[25,50,75],0))
print('tip PCK vel',np.percentile(norm(T[:,:,0]-P[:,:,0])[good]*1000,[5,50,95]))
print('frame',np.median((A.transpose(0,1,3,2)@B)[good],0))
print('tip lengths',np.median(norm(q[good][:,tips]-q[good][:,tips-3]),0),np.median(norm(p[good][:,tips]-p[good][:,tips-3]),0))
print('palm mcp',np.median(norm(q[good][:,tips-3]),0),np.median(norm(p[good][:,tips-3]),0))