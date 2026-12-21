"""Compare skin edge strain on the *same* poses with vs without intermediate rotations."""
from skincheck import *
from scipy.sparse import csr_matrix
def sample(file):
 file=Path(file);m=dict(np.load(file));p,q,_,_=resolve(m)
 a,b,c=F.T;edges=np.unique(np.sort(np.r_[np.stack([a,b],1),np.stack([b,c],1),np.stack([c,a],1)],axis=1),axis=0)
 rest=norm(V[edges[:,0]]-V[edges[:,1]])
 w=np.r_[__import__('surface').weights(Wold)[:,17:].sum(1),np.zeros(len(nail['V']))]
 select=(w[edges].mean(1)>.31)&(rest>.026)&(rest<.4)
 ok=select&(G[edges].max(1)>=2)
 rng=np.random.default_rng(16108);idx=rng.choice(np.flatnonzero(ok),size=min(2700,int(ok.sum())),replace=False)
 verts,i=np.unique(edges[idx],return_inverse=True);ind=i.reshape(-1,2)
 z=mtx(p,q).reshape(len(p),2,33,3,4)[::7][m['valid'][::7]]
 result={}
 for name,W in [('v7',np.load(D/'anatomic.npy')),('v8',np.load(L/'Tune/skin1560.npy'))]:
  T=W[verts,:,None]*np.c_[V[verts],np.ones(len(verts))][:,None]
  mat=csr_matrix(T.reshape(len(verts),-1).astype('f'))
  def err(h):
   x=(mat@h.transpose(1,3,0,2).reshape(132,-1)).reshape(len(verts),-1,3)
   return norm(x[ind[:,0]]-x[ind[:,1]])/rest[idx,None]
  e=np.concatenate([err(z[k:k+75]) for k in range(0,len(z),75)],1)
  result[name]=dict(samples=int(e.size),p05=float(np.percentile(e,5)),p95=float(np.percentile(e,95)),medianAbs=float(np.median(abs(e-1))),collapsedFraction=float(np.mean(e<.72)),stretchedFraction=float(np.mean(e>1.28)))
 print(file,result)
 return result

if __name__=='__main__':
 total={}
 for k in ('Braid','Desk','Domino','Staple','Tiles','Zip'):
  total[k]=sample(L.parent/'AutoHands'/'Reruns'/k/'final.npz')
  print('skin',k,[(s,round(100*(r['collapsedFraction']+r['stretchedFraction']),3))for s,r in total[k].items()],flush=True)
 for name in ['v7','v8']:
  q=[x[name]for x in total.values()]
  n=sum(a['samples'] for a in q)
  print(name,n,100*sum((a['collapsedFraction']+a['stretchedFraction'])*a['samples']for a in q)/n)
 (L/'Check/skin.json').write_text(json.dumps(total,indent=2))
