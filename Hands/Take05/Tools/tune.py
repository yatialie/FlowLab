"""Swing the fourth digit clear of the curved flap following the transfer."""
from surface_lib import *
from scipy.spatial.transform import Rotation as R
import sys
ds=dict(np.load(D/'fourth.npz'));P=ds['P'];Q=ds['Q']
target=sys.argv[1] if len(sys.argv)>1 else 'fifth'
amp=float(sys.argv[2]) if len(sys.argv)>2 else .048
for i in range(181):
 a=amp*np.exp(-((i-116.91)/2.71)**2)
 Q0=input0['framesQ'][i,0]
 # tiny roll about PIP, maintaining phalanx lengths.
 r=Q0@R.from_rotvec([a,-.10*a,.14*a]).as_matrix()@Q0.T
 origin=P[i,0,9].copy()
 P[i,0,9:11]=origin+(P[i,0,9:11]-origin)@r.T
 Q[i,0,9:11]=r@Q[i,0,9:11]
 ds['J'][i,0,2,1:]=origin+(ds['J'][i,0,2,1:]-origin)@r.T
 ds['kps'][i,0,10:13]=ds['J'][i,0,2,1:]
 # Keep the middle nail on the upper side while crossing the rounded corner.
 a0=.032*np.exp(-((i-81.25)/3.15)**2)
 turn=Q0@R.from_rotvec([-.11*a0,a0,-.05*a0]).as_matrix()@Q0.T
 origin=P[i,0,6].copy()
 P[i,0,6:8]=origin+(P[i,0,6:8]-origin)@turn.T
 Q[i,0,6:8]=turn@Q[i,0,6:8]
 ds['J'][i,0,1,1:]=origin+(ds['J'][i,0,1,1:]-origin)@turn.T
 ds['kps'][i,0,6:9]=ds['J'][i,0,1,1:]
v=ds['kps']@input0['C'].T
ds['pixel']=v[...,:2]*[1,-1]*input0['foc']/(input0['dist']-v[...,2:])+input0['princip']
ds['err']=np.linalg.norm(ds['pixel']-ds['observed'],axis=-1)
np.savez(D/(target+'.npz'),**ds)
print('saved',target,'correction',np.degrees(amp),'degrees')