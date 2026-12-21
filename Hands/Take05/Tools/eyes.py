from letter import *
from scipy.ndimage import gaussian_filter1d as gf
from scipy.spatial.transform import Rotation as Rot
cal=dict(np.load(D/'cal.npz'));F=cal['F']
def ramp(a,b):
 t=np.clip((F-a)/(b-a),0,1)
 return t*t*(3-2*t)
def unit(x):return x/np.linalg.norm(x,axis=-1,keepdims=True)
def basis(eye,target):
 d=unit(target-eye);right=unit(np.cross(d,[0.,0.,1.]));up=np.cross(right,d)
 return np.stack([right,up,d],-1)
def screen(p,eye,look):
 q=(p-eye)@basis(eye,look)
 return q[:,:2]/q[:,2:]
def solve():
 z=ramp(63,102);late=ramp(122,179)
 cam=np.zeros((181,8))
 cam[:,0]=.11+.72*ramp(6,49)-1.14*z+1.42*late
 cam[:,1]=-37.5+1.84*ramp(3,49)-2.28*z-2.31*late
 cam[:,2]=53.5-1.29*ramp(2,49)+1.73*z+3.24*late
 cam[:,3]=1.24+1.02*ramp(1,46)-2.87*z+3.28*late
 cam[:,4]=-.91+.66*ramp(1,37)+1.14*z+1.33*late
 cam[:,5]=1.4+7.42*z+6.6*late
 cam[:,6]=51.+3.12*late
 cam[:,7]=.44-.64*ramp(1,46)-.52*z+1.35*late
 pts=[np.vstack(models(cal,i)) for i in F]
 for j in range(4):
  ratio=np.array([screen(pt,c[:3],c[3:6])for pt,c in zip(pts,cam)])
  mid=(ratio.max(1)+ratio.min(1))*.5
  cam[:,3]+=gf(mid[:,0],9)*17
  cam[:,4]+=gf(mid[:,1],9)*20
  cam[:,5]+=gf(mid[:,1],9)*18
  lens=np.degrees(np.arctan(np.abs(ratio[:,:,1]).max(1)*16/9/.87))*2
  cam[:,6]=np.maximum(cam[:,6],gf(lens,10)+.7)
 cam=gf(cam,.80,axis=0)
 for i in [0,42,65,80,95,120,140,151,160,170,180]:
  c=cam[i];ratio=screen(pts[i],c[:3],c[3:6])*[1,16/9]/np.tan(np.radians(c[6]*.5))
  print(i,'eye',c.round(2),'range',ratio.min(0).round(2),ratio.max(0).round(2))
 np.save(D/'cam.npy',cam)
 np.savetxt(L/'NightShift/Content/Timing/Letter.csv',cam,delimiter=',',fmt='%.7f')
if __name__=='__main__':solve()