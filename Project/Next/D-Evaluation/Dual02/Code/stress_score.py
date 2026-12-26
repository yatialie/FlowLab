"""Score CPU trials only after the perturbation runs. No reading from this module during any fit."""
from geometry import *
from score import bend
def measure(k,p):
 d=np.load(p)
 f=load(p.with_suffix('.json'))
 assert f['output']==sha(p) and f['solver']==sha(S/'recover.py') and f['script']==sha(Path(__file__).with_name('stress.py'))
 m=np.load(BASE/'Checks'/(k+'110-same.npz'))
 ref=m['ref'];pred=d['xyz'].astype(float);v=d['valid']
 mask=m['mask'][:,:,4::4];occ=mask&m['blocked'][:,:,4::4]
 pred[~v]=np.nan
 tip=np.linalg.norm(((pred-pred[:,:,:1])-(ref-ref[:,:,:1]))[:,:,4::4],axis=-1)*10
 return dict(hit=tip<20,occ=occ,wrist=np.linalg.norm(pred[:,:,0]-ref[:,:,0],axis=-1)*10,hinge=abs(bend(pred)-bend(ref)),valid=v,obs=d['direct'].any(0))
def table(views):
 data={}
 for view in views:
  folder=D.parent/'Checks/Stress'/view
  result={}
  for p in sorted(folder.glob('Rifle-*.npz')):
   tag=p.stem.split('-',1)[1]
   ds=[measure(k,folder/(k+'-'+tag+'.npz'))for k in M]
   result[tag]={key:np.concatenate([r[key]for r in ds]) for key in ds[0]}
  common=result['A']['valid']&result['nominal']['valid']
  data[view]={}
  for tag,x in result.items():
   v=x['valid'];o=x['occ'];h=x['hit'];w=x['wrist'];c=common&v
   assert o.sum()==930 and h.size==2520
   scores=dict(hits=int(h.sum()),occ=int((h&o).sum()),wrist=float(np.median(w[v])),common=int(c.sum()),median=float(np.median(w[c])),p90=float(np.percentile(w[c],90)),angle=float(np.nanmean(x['hinge'])),direct=int(x['obs'].sum()),interp=int((v&~x['obs']).sum()),lost=int((~v).sum()),all10=int(h.all((1,2)).sum()),rifle=int(h[:132].sum()),pistol=int(h[132:].sum()),Rindex=int(h[:132,1,1].sum()))
   data[view][tag]=scores
   print(view,tag,scores['hits'],scores['occ'],scores['common'],round(scores['median'],2),round(scores['p90'],2),scores['lost'])
 save(D.parent/'Checks/stress.json',data)
if __name__=='__main__':table(sys.argv[1:] or ['B0','B1','B2'])


