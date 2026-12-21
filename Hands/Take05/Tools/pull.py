# Use the *lower* edge of the card for timing in addition to tracking the top
# edge. The front cutout first shows the lower edge clearly around frame 142.
from pathlib import Path
import numpy as np,sys,json
from scipy.spatial.transform import Rotation as Rot
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d as gf
from letter import *
d=dict(np.load(D/'final.npz'));c=dict(np.load(D/'prop.npz'))
oldp=c['objects'].copy();oldq=c['framesQ'].copy();F=c['F']
a=np.array([[0,0,0,0],[125,0,0,0],[132,.18,.33,.04],[137,.70,1.13,.074],[142,1.15,1.7,.085],[146,1.45,2.33,.086],[149,1.53,2.24,.077],[152,1.37,1.18,.05],[154,1.17,1.47,.36],[157,1.04,1.89,.79],[161,.73,1.18,.62],[166,.28,.42,.31],[171,.0,0,0],[180,0,0,0]])
amt=gf(PchipInterpolator(a[:,0],a[:,1:])(F),1.2,axis=0)
mirror=np.diag([1.,-1.,1.])
def correct(i,drop,yaw,tx):
 f=oldq[i,1];p=oldp[i,2];q=oldq[i,2];k=oldp[i,1]
 R=f@Rot.from_euler('z',-yaw,degrees=True).as_matrix()@f.T
 shift=f@np.array([tx,-drop,0.])
 newp=p+shift;newq=R@q
 base=f.T@(newp-k);basis=f.T@newq
 # Check lateral clearance of the insert, including the lower corner.
 if i<=156:
  v=(H-.235-base[1]-CW*basis[1,0])/basis[1,1]
  if v>-.18:
   dx=base[0]+basis[0,0]*CW+np.clip(v+.17,0,CH)*basis[0,1]-W+.145
   if dx>0:
    shift-=f[:,0]*dx;newp-=f[:,0]*dx
 for key in ['P','xyz','J','kps']:
  d[key][i,0]=(d[key][i,0]-p)@R.T+newp
 for key in ['Q','H']:
  d[key][i,0]=R@d[key][i,0]
 c['objects'][i,2]=newp;c['framesQ'][i,2]=newq
 c['bodyP'][i,2:]=(c['bodyP'][i,2:]-p)@R.T+newp
 c['bodyQ'][i,2:]=R@c['bodyQ'][i,2:]
if __name__=='__main__':
 factor=float(sys.argv[2]) if len(sys.argv)>2 else 1.
 name=sys.argv[1] if len(sys.argv)>1 else 'exit'
 for i in range(181):
  if amt[i,0]>.0001:correct(i,*(amt[i]*factor))
 pts=d['kps']
 d['pixel']=pts[...,:2]*[1,-1]*c['foc']/(c['dist']-pts[...,2:])+c['princip']
 d['err']=np.linalg.norm(d['pixel']-d['observed'],axis=-1)
 d['bodyP']=c['bodyP'];d['bodyQ']=c['bodyQ']
 np.savez(D/(name+'.npz'),**d);np.savez(D/(name+'-prop.npz'),**c)
 v=c['objects'][:,2]+c['framesQ'][:,2,:,1]*CH
 u=v[:,:2]*[1,-1]*c['foc']/(c['dist']-v[:,2:])+c['princip']
 print('projected top residual',np.percentile(np.linalg.norm(u-c['observed_card'][:,0],axis=1),[50,95,100]),'hand',np.percentile(d['err'],[50,95,100]))
 for i in range(137,157):
  p=(c['objects'][i,2]-c['objects'][i,1])@c['framesQ'][i,1]
  q=c['framesQ'][i,1].T@c['framesQ'][i,2]
  print(i,(p[1]+(np.array([5.,7.5,10.4,14.4])-p[0])*q[1,0]/q[0,0]).round(2),'res',np.round(u[i]-c['observed_card'][i,0]),'z',round(p[2],3))
