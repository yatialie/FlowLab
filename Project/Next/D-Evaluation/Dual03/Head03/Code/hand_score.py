"""Separate UE reference scoring. Opaque prop ray masks in moving views are computed only here."""
from play import *
from judge import stats as metrics
def get(k):
 return {'status':np.isfinite(np.load(E/(k+'-base-poses.npz'))['Aligned'][:,0,0]).astype(int)}
sys.path.insert(0,str(L/'Scripts'))
from joints_eval import joints,bend
import ray_eval as ar
import csv
def norm(x):return np.linalg.norm(x,axis=-1)
def to_camera(x,y,c):return np.einsum('nhkj,nji->nhki',x-c[:,None,None,:],y)
def reference(k):
 n,names=stream_header(T/(k+'.src'))
 world,_=joints(B/(k+'-A')/'poses.bin',names)
 assert sha(B/(k+'-A')/'poses.bin')==sha(B/(k+'-B')/'poses.bin')
 source=k
 if k=='Free':
  y,c=readcam(B/(k+'-A')/'views.bin');ref=to_camera(world,y,c)
  t=ref[:,:,4::4];inside=(np.abs(t[...,:2])<t[...,2:]*np.tan(np.radians(37))*np.array([1,.75])).all(-1)
  return ref,inside,np.zeros_like(inside),np.ones_like(inside)
 tris,org,target,H=ar.readgeo(source)
 idx=np.arange(n)
 if k=='Fast':idx=np.minimum(idx,2*len(org)-1-idx)
 target=target[idx];org=org[idx];H=H[idx]
 assert np.max(abs(target-org[:,None,None,:]-np.einsum('bhpi,bij->bhpj',world@ar.cam2stage,H)))<.0001
 tree=ar.maketree(tris)
 def inspect(cam):
  y,c=readcam(B/(k+'-'+cam)/'views.bin')
  x=to_camera(world,y,c)
  tips=x[:,:,4::4];slope=np.tan(np.radians(load(B/(k+'-'+cam)/'verified.json')['cfg']['fov']/2))*np.array([1,3/4 if cam=='A' else 9/16])
  inside=(tips[...,2]>1.5)&(np.abs(tips[...,:2])<tips[...,2:]*slope).all(-1)
  start=org+np.einsum('bi,bij->bj',c@ar.cam2stage,H)
  blocked=ar.intersects(tris,tree,np.repeat(start,10,0),target[:,:,4::4].reshape(-1,3)).reshape(inside.shape)
  return x,inside,blocked
 ref,a,oa=inspect('A');_,b,ob=inspect('B')
 return ref,a,a&oa,b&~ob
def read_sol(k,mode,ref,ue):
 key=k+'-'+mode+'-fit'
 f=J/key/'solution.npz'
 assert sha(f)==load(E/(k+'-fit.json'))['results'][mode]['solution']
 d=np.load(f);v=d['valid'];obs=d['direct']
 pred=d['xyz'].astype(float)
 if ue:
  p=E/(key+'.bin')
  assert sha(p)==load(E/(k+'-replayed.json'))['checks'][key]['sha']
  x,_=joints(p,stream_header(T/(key+'.src'))[1])
  assert 10*norm(x[v]-pred[v]).max()<.02
  pred=x
 pred[~v]=np.nan
 wrist=10*norm(pred[:,:,0]-ref[:,:,0])
 tip=10*norm(((pred-pred[:,:,:1])-(ref-ref[:,:,:1]))[:,:,4::4])
 rel=abs(bend(pred)-bend(ref))
 return dict(hit=tip<20,tip=tip,wrist=wrist,flex=rel,valid=v,seen=obs.any(0),a=obs[0] if mode!='B' else np.zeros_like(v),b=obs[-1] if mode not in ('D','A') else np.zeros_like(v))
def count(h,m):return int((h&m).sum())
def compare(x,y,m):
 a=x['hit'];b=y['hit'];pick=x['valid']&y['valid']
 return dict(n=int(m.sum()),before=count(a,m),after=count(b,m),gain=count(b&~a,m),loss=count(a&~b,m),net=count(b,m)-count(a,m))
def pair_counts(a,b):
 c=a['valid']&b['valid']
 return dict(common=int(c.sum()),beforeMm=metrics(a['wrist'][c]),afterMm=metrics(b['wrist'][c]),beforeFlex=float(a['flex'][c].mean()),afterFlex=float(b['flex'][c].mean()),before=int(a['hit'][c].sum()),after=int(b['hit'][c].sum()))
def brief(d):
 masks=d['masks'];v=d['A']['valid']&d['Motion']['valid']&d['Full']['valid']
 out={}
 for method in METHODS:
  x=d[method];h=x['hit'];ok=x['valid']
  state=[int(x['seen'].sum()),int((ok&~x['seen']).sum()),int((~ok).sum())]
  assert sum(state)==ok.size
  out[method]=dict(hits=int(h.sum()),n=h.size,percent=round(100*float(h.mean()),3),fingers=h.sum(0).tolist(),all10=int(h.all((1,2)).sum()),wristMm=metrics(x['wrist']),angle=float(np.nanmean(x['flex'])),states=state,
      wristOnCommon=metrics(x['wrist'][v&ok]),angleOnCommon=float(x['flex'][v&ok].mean()),commonHits=int(h[v&ok].sum()),
      groups={name:compare(d['A'],x,m)for name,m in masks.items()})
 out['paired']={name:pair_counts(d[name],d['Full'])for name in ['D','A','Wall','Motion','B']}
 out['MotionVsFull']=compare(d['Motion'],d['Full'],masks['all'])
 return out
def one(k,ue=True):
 ref,inside,occ,clear=reference(k);s=get(k)['status']
 data={m:read_sol(k,m,ref,ue)for m in METHODS}
 data['masks']=dict(all=np.ones_like(inside),outside=~inside,occ=occ,clear=inside&~occ,complement=occ&clear,fallback=np.broadcast_to(s[:,None,None]==0,inside.shape))
 a=data['A'];b=data['Full']
 assert np.array_equal(a['hit'][s==0],b['hit'][s==0]) and np.array_equal(a['valid'][s==0],b['valid'][s==0])
 assert np.allclose(a['wrist'][s==0],b['wrist'][s==0],equal_nan=True,atol=.002)
 if ue:
  np.savez_compressed(E/(k+'-score.npz'),status=s,**{m+'_'+key:x for m,g in data.items()for key,x in g.items()})
 return data
def main(ue=True,clips=CLIPS):
 bank={k:one(k,ue)for k in clips}
 result={}
 for k in list(clips)+(['actions','all'] if len(clips)==3 else []):
  if k in bank:data=bank[k]
  else:
   group=clips if k=='all'else CLIPS[:2]
   data={m:{key:np.concatenate([bank[c][m][key]for c in group])for key in bank[clips[0]][m]}for m in bank[clips[0]]}
  result[k]=brief(data)
  print(k,[(name,result[k][name]['hits'],round(result[k][name]['wristOnCommon']['median'],2),result[k][name]['states'])for name in METHODS])
  print('OCC',result[k]['Full']['groups']['occ'],'all',result[k]['Full']['groups']['all'])
  if k in bank:
   v=data['Full']['hit'].sum((1,2)).astype(int);u=v-data['A']['hit'].sum((1,2))
   result[k]['examples']=dict(gain=[int(u.argmax()),int(u.max())],loss=[int(u.argmin()),int(u.min())],min=[int(v.argmin()),int(v.min())])
 if not ue:return
 save(E/'hands.json',result)
 with (E/'hand-frames.csv').open('w',encoding='utf-8-sig',newline='')as f:
  writer=csv.writer(f);writer.writerow('clip,frame,hand,spatial_state,mode,obsA,obsB,active,wrist_mm,hit20,occ_A,clearB_from_occ,thumb_mm,index_mm,middle_mm,ring_mm,little_mm'.split(','))
  def num(x):return round(float(x),5)if np.isfinite(x)else ''
  for k,d in bank.items():
   s=get(k)['status']
   for i,h in np.ndindex(d['A']['valid'].shape):
    for mode in METHODS:
     x=d[mode]
     writer.writerow([k,i,'LR'[h],s[i],mode,*[int(x[t][i,h])for t in ('a','b','valid')],num(x['wrist'][i,h]),int(x['hit'][i,h].sum()),int(d['masks']['occ'][i,h].sum()),int(d['masks']['complement'][i,h].sum()),*map(num,x['tip'][i,h])])
if __name__=='__main__':
 if len(sys.argv)>1:main(False,sys.argv[1:])
 else:main()

