"""Visibility-aware exclusion of duplicate hypotheses on a clipped single palm.
This is an additional estimation stage, never a change to the original observations on disk."""
from fusion import *
from scipy.ndimage import uniform_filter1d
def deduplicate(a):
 d={k:v.copy() for k,v in a.items()};uv=d['uv'];xyz=d['xyz'];n=len(xyz);sz=d['size']
 valid=d['valid'];observed=d['obs'];fps=float(d['fps'])
 inside=((uv>=0)&(uv<sz)).all(-1)
 extent=np.maximum(1,norm(uv.max(-2)-uv.min(-2)))
 dist=norm(uv[:,0]-uv[:,1]);ratio=np.mean(dist,axis=1)/np.maximum(1,extent.mean(-1))
 separation=norm(xyz[:,0,0]-xyz[:,1,0])
 bothOutside=(~inside[:,:,0]).all(-1)
 low=inside.sum(-1).max(-1)<13
 # Require two strongly overlapping predictions at the same image boundary,
 # apparent depth agreement, and two wrists that cannot be directly checked.
 sameEdge=(((uv[:,0,0]<0)&(uv[:,1,0]<0))|((uv[:,0,0]>=sz)&(uv[:,1,0]>=sz))).any(-1)
 conflict=(valid.all(1)&bothOutside&sameEdge&low&(ratio<.224)&(separation<.058))
 kept=np.zeros((n,2),bool);removed=np.zeros_like(kept)
 for start,end in intervals(np.ones(n,bool),d['cuts']):
  # Evaluate track support in both directions. Never borrow continuity across a shot boundary.
  s=slice(start,end);q=d['score'][s]
  evidence=np.where(observed[s],q+.28*(d['source'][s]==3)+.22*inside[s].mean(2),0.)
  evidence*=np.where(conflict[s,None],.35,1.)
  strength=gaussian_filter1d(evidence,max(2,.41*fps),axis=0,mode='constant')
  for i,j in intervals(conflict[s],np.zeros(end-start,bool)):
   average=np.mean(strength[i:j],axis=0)+np.mean(evidence[i:j],axis=0)*.30
   if abs(average[0]-average[1])<.085:continue # insufficient basis to change identity
   h=int(average.argmax());idx=slice(start+i,start+j);kept[idx,h]=True;removed[idx,1-h]=True
 d['risk'][conflict]=np.maximum(d['risk'][conflict],.88)
 for k in ['obs','valid']:d[k][removed]=False
 for k in ['score','source']:d[k][removed]=0
 for k in ['xyz','uv','touch','fingers']:d[k][removed]=np.nan
 d['edgeConflict']=conflict;d['edgeRejected']=removed
 return d
def apply(dest,source=None):
 dest=Path(dest);src=Path(source) if source else dest
 dest.mkdir(exist_ok=True,parents=True)
 key=src/'fusion.npz';a=dict(np.load(key));out=deduplicate(a)
 if src.resolve()==dest.resolve():np.savez(dest/'consensus.npz',**a)
 np.savez(dest/'fusion.npz',**out)
 print('Boundary check',out['edgeConflict'].sum(),'rejected',out['edgeRejected'].sum(0),'visible',out['obs'].sum(0))
 return bool(out['edgeRejected'].any())
if __name__=='__main__':apply(*sys.argv[1:])