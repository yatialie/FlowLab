"""Damped free edge response in the insert's moving frame. Distance along the edge is constant."""
from letter import *
a=dict(np.load(D/'cal.npz')); F=a['F']
T=a['objects'][:,2];R=a['framesQ'][:,2];normal=R[:,:,2]
samples=T+R@np.array([10.48,8.66,0.])
acc=np.gradient(np.gradient(samples,axis=0),axis=0)*30*30
acc=np.clip((acc*normal).sum(1),-465,465)
q=np.clip((F-153.)/5.5,0,1);openFraction=q*q*(3.-2*q)
omega=25.;zeta=.37
flex=np.zeros(len(F));x=v=0.
for i in range(len(F)):
 y=.42*openFraction[i]*np.clip(normal[i,2]+acc[i]/981,.30,1.42)
 for k in range(6):
  v+=(omega**2*(y-x)-2*omega*zeta*v)/180.
  x+=v/180.
 flex[i]=x
base=np.arange(9)*CW/8.;dx=base[1]
bend=-np.maximum(0.,1-base[None,:]/(4*dx))*flex[:,None]*2./(4*dx)
cp=np.zeros((len(T),9,3));cq=np.zeros((len(T),9,3,3))
for j,k in enumerate(base):
 cp[:,j]=T+R[:,:,0]*k
 cq[:,j]=R@np.array([rotations(0,t,0) for t in bend[:,j]])
for i in range(3,-1,-1):
 cp[:,i]=cp[:,i+1]-dx*.5*(cq[:,i+1,:,0]+cq[:,i,:,0])
a['bodyP']=np.concatenate([a['objects'][:,:2],cp],axis=1)
a['bodyQ']=np.concatenate([a['framesQ'][:,:2],cq],axis=1)
a['bend']=flex
np.savez(D/'prop.npz',**a)
print('free edge mm',flex[150::3]*10,flex.max()*10)
