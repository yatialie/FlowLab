from pathlib import Path
import sys,csv,json
from scipy.spatial.distance import pdist
from surface_lib import *
from letter import CW,CH,W,H,lip,lid,BACK,FRONT,TH,TAIL
from holds import items
# All distances are measured at named material points and on a local part of the fingertip.
def local(data,h,ids,o,b,e):
 sl=slice(b,min(e+1,180));K=len(data['P'][sl])
 P=data['P'][sl,h];Q=data['Q'][sl,h]*xflips[h]
 v0=np.c_[v[ids],np.ones(len(ids))];X=(w[ids,:,None]*v0[:,None]).reshape(len(ids),-1)
 xyz=X@np.concatenate([Q,P[:,:,:,None]-Q@A[...,None]],3).transpose(0,1,3,2).reshape(K,-1,3)
 op= (data['bodyP'] if 'bodyP' in data else input0['objects'])[sl,o]
 oq= (data['bodyQ'] if 'bodyQ' in data else input0['framesQ'])[sl,o]
 shift=0.
 if o==2 and 'bodyP' in data and data['bodyP'].shape[1]>3:
  op=data['bodyP'][sl,7];oq=data['bodyQ'][sl,7]
  shift=np.array([5*CW/8,0.,0.])
 uv=(xyz-op[:,None])@oq+shift
 x,y,z=uv.transpose(2,0,1)
 east=CW if o==2 else W
 north=CH if o==2 else (lip(x) if o==1 else lid(x))
 a=np.maximum.reduce([-x,x-east,-y-(TAIL if o==2 else 0.),y-north])
 sig=np.sqrt(np.maximum(0.,a)**2+np.maximum(0.,np.abs(z)-[BACK,FRONT,TH][o])**2)
 return uv*10,sig*10
def measure(name):
 data=dict(np.load(D/(name+'.npz')))
 fn=L/'Review'/(name+'-touch.csv')
 rec=np.genfromtxt(fn,names=True,dtype=None,encoding='utf8',delimiter=',')
 anchor=[]
 for h,k,o,b,e,ix,*other in items:
  sd='RL'[h];f='IMRPT'[k];obj=['back','pocket','card'][o]
  r=rec[(rec['hand']==sd)&(rec['object']==obj)&(rec['finger']==f)&(rec['frame']>=b)&(rec['frame']<=min(e,179))]
  ids=np.flatnonzero((g==4+3*k)&(np.arange(len(g))<ns))
  uv,sep=local(data,h,ids,o,b,e);j=list(ids).index(ix)
  dr=pdist(uv[:,j,:2]).max()
  wt=np.exp(-((sep-sep.min(1)[:,None])/.39)**2)
  cent=(uv[:,:,:2]*wt[...,None]).sum(1)/wt.sum(1)[:,None]
  noisy=pdist(np.stack([r['u_mm'],r['v_mm']],1)).max()
  result=[sd,f,obj,b,min(e,179),ix,*np.round([np.percentile(r['mm'],95),np.max(r['mm']),np.percentile(sep[:,j],95),dr,pdist(cent).max(),noisy],4)]
  anchor.append(result)
  print(sd+f,obj,b,e,np.round(result[6:],3),'worst frame',r['frame'][r['mm'].argmax()])
 with (L/'Review'/(name+'-holds.csv')).open('w',newline='') as f:
  wr=csv.writer(f);wr.writerow(['hand','digit','object','first','last','marker','gap_p95_mm','gap_max_mm','marker_approx_p95_mm','marker_drift_mm','centroid_drift_mm','nearest_drift_mm']);wr.writerows(anchor)
 print('MAX',np.max([x[6:] for x in anchor],0))
if __name__=='__main__':measure(sys.argv[1])