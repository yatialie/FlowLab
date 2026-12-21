# Final linear limb clearance and index relaxation based on the distal flexion in the actual take.
from surface_lib import *
import sys
from scipy.spatial.transform import Rotation as Rot
from scipy.ndimage import gaussian_filter1d as smooth
first=sys.argv[1] if len(sys.argv)>1 else 'pass7'
last=sys.argv[2] if len(sys.argv)>2 else 'pass8'
data=dict(np.load(D/(first+'.npz')))
def gate(lo,hi):
 z=np.clip((F-lo)/(hi-lo),0,1)
 return z*z*(3-2*z)
P=data['P'];Q=data['Q']
# Raise forearm on the approach to the roll, about the wrist pivot; preserve palm pose.
a=np.exp(-((F-539.)/12.)**2)
Q[:,1,1]=Rot.from_euler('x',-6.35*a,degrees=True).as_matrix()@Q[:,1,1]
# The relaxed index remains independent of the two digits delivering the left-side pinch.
def frame(theta,beta,twist):
 c,s=np.cos(theta),np.sin(theta)
 x=np.stack([c,s,0*s],-1)
 y=np.stack([-s*np.cos(beta),c*np.cos(beta),np.sin(beta)],-1)
 x=x*np.cos(twist)[...,None]+np.cross(y,x)*np.sin(twist)[...,None]
 return np.stack((x,y,np.cross(x,y)),axis=-1)
rest=input0['rest'][0]
alpha=data['ang'][:,1,0].copy()
observed=input0['angles0'][:,1,0]
mix=gate(552,571)[:,None]
# Smooth the distal curl and reduce the end hook. Keep the recorded variation.
orig=alpha.copy()
alpha[...,0]+=mix*(np.clip(observed[...,0]*np.array([.62,.67,.69]),np.deg2rad([-5.,16.,22.]),np.deg2rad([16.,39.,56.]))-alpha[...,0])*.76
alpha[...,1]+=mix*np.deg2rad([3.,3.,4.])
alpha+=(smooth(alpha,1.35,axis=0)-alpha)*mix[...,None]
data['ang'][:,1,0]=alpha
ori=frame(alpha[...,0],alpha[...,1],data['twist'][:,1,0])@frame(rest[:,0],rest[:,1],rest[:,0]*0).transpose(0,2,1)
M=np.diag([-1.,1.,1.])
hh=data['H'][:,1,None]
Q[:,1,2:5]=hh@M@ori@M
j=P[:,1,2:3]+np.cumsum((Q[:,1,2:5]@(input0['E'][0]*[-1,1,1])[...,None])[...,0],1)
P[:,1,3:5]=j[:,:2]
data['J'][:,1,0,1:]=j;data['kps'][:,1,2:5]=j
v=data['kps']@input0['C'].T
data['pixel']=v[...,:2]*[1,-1]*input0['foc']/(input0['dist']-v[...,2:3])+input0['princip']
data['err']=np.linalg.norm(data['pixel']-data['observed'],axis=-1)
print('index delta',np.round(np.rad2deg(alpha[-1]-orig[-1]),2),'px',np.percentile(data['err'],[5,50,90,95]))
np.savez(D/(last+'.npz'),**data)
