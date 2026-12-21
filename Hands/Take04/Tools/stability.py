from surface_lib import *
import sys
from scipy.spatial.distance import pdist
from scipy.ndimage import gaussian_filter1d
# Each interval denotes actual press/hold, not initial roll-on or intentional change of grip.
patches=[(1,0,422,501,5980),(1,4,422,501,16391),(0,4,524,574,4407),(0,0,525,578,5923),(0,1,525,577,16441),(1,4,571,601,7633),(1,2,572,601,14456)]
def samples(data,h,ids,a0,b0):
 n=slice(a0-422,b0+1-422)
 P=data['P'][n,h];Q=data['Q'][n,h]*xflips[h]
 v0=np.c_[v[ids],np.ones(len(ids))]
 X=(w[ids,:,None]*v0[:,None]).reshape(len(ids),-1)
 surf=X@np.concatenate([Q,P[:,:,:,None]-Q@A[...,None]],3).transpose(0,1,3,2).reshape(len(P),-1,3)
 ln=(surf-input0['p'][n,None])@input0['q'][n]
 x,y=ln[:,:,0]/S,ln[:,:,1]/S;bu,bv,bc=input0['flex'][n].T[:,:,None]
 z=ln[:,:,2]-4*bu*x*(1-x)-4*bv*y*(1-y)-bc*x*y
 ed=np.maximum.reduce([-x*S,-y*S,(x+y-1)*S*.70710678])
 sep=np.sqrt(np.maximum(ed,0)**2+np.maximum(abs(z)-.035,0)**2)
 return np.concatenate((ln[:,:,:2],z[:,:,None]),2)*10,sep*10
def analyze(name):
 data=dict(np.load(D/(name+'.npz')))
 rec=np.genfromtxt(L/'Review'/(name+'-touch.csv'),names=True,dtype=None,encoding='utf8',delimiter=',')
 for h,k,f1,f2,ix in patches:
  side='RL'[h];digit='IMRPT'[k]
  r=rec[(rec['frame']>=f1-422)&(rec['frame']<=f2-422)&(rec['hand']==side)&(rec['finger']==digit)]
  ids=np.flatnonzero((g==4+k*3)&(np.arange(len(g))<ns))
  uv,sep=samples(data,h,ids,f1,f2)
  idx=list(ids).index(ix)
  dr=pdist(uv[:,idx,:2]).max()
  weights=np.exp(-((sep-sep.min(1)[:,None])/.39)**2)
  centroid=(uv[:,:,:2]*weights[...,None]).sum(1)/weights.sum(1)[:,None]
  print(side+digit,f1,f2,'gap',np.percentile(r['mm'],[50,95,100]).round(2),'patch',np.percentile(sep[:,idx],[50,95,100]).round(2),'slip',round(dr,3),'centroid',round(pdist(centroid).max(),3),'nearest',round(pdist(np.stack([r['u_mm'],r['v_mm']],1)).max(),3))
 for i in range(2):
  for key in ('xyz','J','Q'):
   ar=data[key][:,i]
   vel=np.linalg.norm(np.diff(ar,axis=0),axis=-1).reshape(180,-1)
   acc=np.linalg.norm(np.diff(ar,n=2,axis=0),axis=-1).reshape(179,-1)
   print('RL'[i],key,'vel max',round(vel.max(),3),'acc max',round(acc.max(),3),'worst frames',np.argsort(acc.max(1))[-8:]+423)
if __name__=='__main__':analyze(sys.argv[1])
