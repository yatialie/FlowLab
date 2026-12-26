"""Estimate a constant frame offset from epipolar agreement, then infer approx. scale from pretrained FAH depth priors.
Only RGB detector outputs and the unscaled image reconstruction are used. No UE geometry or target hand dimensions.
"""
from dual import *
sys.path.insert(0,str(L/'Scripts'))
from evidence import extract
def norm(x):return np.linalg.norm(x,axis=-1)
def sample(a,b,h,offset,injection=0):
 n=len(a['obs']);i=np.arange(n);j=i+offset-injection
 # Pad edges as missing, do not wrap a frame past either clip end.
 ok=(j>=0)&(j<len(b['obs']))&(j+injection>=0)&(j+injection<len(b['obs']))&np.isfinite(h[:,0,0])
 i=i[ok];j=j[ok]
 u,v=np.where(a['obs'][i]&b['obs'][j]&(a['q'][i]>.025)&(b['q'][j]>.025))
 ia=i[u];ib=j[u]
 r=h[ia,:3,:3];t=h[ia,:3,3]
 e=t/norm(t)[:,None]
 # Angular distance of B rays from the epipolar planes induced by corresponding A rays, and vice versa.
 x=a['rays'][ia,v]@r.transpose(0,2,1);y=b['rays'][ib,v]
 nx=np.cross(e[:,None,:],x);ny=np.cross(e[:,None,:],y)
 angle=np.abs((nx*y).sum(-1))*np.sqrt(2/(norm(nx)**2+norm(ny)**2).clip(.02))
 inside=(a['uv'][ia,v]>=0).all(-1)&(a['uv'][ia,v]<[3840,2160]).all(-1)&(b['uv'][ib,v]>=0).all(-1)&(b['uv'][ib,v]<[3840,2160]).all(-1)
 keep=inside.sum(1)>=8
 per=np.nanmedian(np.where(inside[keep],angle[keep],np.nan),axis=1)
 prior=b['x'][ib,v]-a['x'][ia,v]@r.transpose(0,2,1)
 # Robust voting from the wrist and four MCP joints. The unit is inherited from FAH.
 s=(prior*t[:,None,:]).sum(-1)/(t*t).sum(1)[:,None]
 scale=np.median(s[:,[0,5,9,13,17]],axis=1)
 return per,scale[keep]
def find(a,b,h,injection):
 scores=[];counts=[]
 for shift in range(-10,11):
  e,_=sample(a,b,h,shift,injection)
  scores.append(float(np.mean(np.minimum(e,.055))*1000) if len(e)>=15 else 1e3)
  counts.append(len(e))
 best=int(np.argmin(scores))
 return dict(offset=best-10,cost=scores[best],votes=counts[best],curve=scores)
def solve(k):
 a,b=[dict(np.load(J/(k+'-'+c)/'rays.npz'))for c in 'AB']
 path=J/k/'blind.npz'
 rec=load(J/k/'blind.json')
 assert sha(path)==rec['output']
 h=np.load(path)['h']
 shifts=find(a,b,h,0)
 e,s=sample(a,b,h,shifts['offset'])
 ok=(s>0)&(e<.035)
 scale=float(np.median(s[ok]))if ok.any()else None
 valid=(shifts['cost']<32 and int(ok.sum())>=18 and scale is not None)
 print(k,shifts,round(scale,3)if scale else None,int(ok.sum()),flush=True)
 auto=h.copy()
 if valid:auto[:,:3,3]*=scale
 else:auto[:]=np.nan
 m=(np.arange(len(auto))+shifts['offset'])
 auto[(m<0)|(m>=len(auto))]=np.nan
 np.savez_compressed(J/k/'metric.npz',h=auto,offset=shifts['offset'],Bindex=m)
 record=dict(accepted=valid,s=scale,iqr=np.percentile(s[ok],[25,75]).tolist()if ok.any()else None,priorVotes=int(ok.sum()),sync=shifts,model=sha(TOOLS.parent.parent/'weights/fah/model.pt'),source=sha(path),code=sha(Path(__file__)),obs=[sha(J/(k+'-'+c)/'rays.npz') for c in 'AB'],metric=sha(J/k/'metric.npz'))
 save(J/k/'scale.json',record)
 # Inject offsets only after writing the estimate. No labels feed the estimate.
 trials=[dict(injected=inj,estimate=find(a,b,h,inj)) for inj in [-4,-2,-1,0,1,2,4]]
 print(k,[x['estimate']['offset']-x['injected']for x in trials],flush=True)
 save(E/(k+'-offsets.json'),trials)
if __name__=='__main__':
 for k in sys.argv[1:]:
  for cam in 'AB':extract(k,cam)
  solve(k)

