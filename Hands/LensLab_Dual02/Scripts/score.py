"""Post-run evaluator. Compare engine readbacks with the unchanged original, no rotation/scale/time alignment."""
import csv
from evidence import *
from audit_rays import groups
MODES=('Single','OnlyB','Dual')
def joints(p,names):
 v=readback(p,names)
 ids=[names.index(tag+'_'+s) for s in ('l','r')for tag in ['hand']+[d+'_0'+str(i)for d in DIGITS for i in range(1,4)]]
 lengths=load(Q/'lengths.json')
 ends=np.array([[lengths[d+'_03_'+s][0]*100 for d in DIGITS]for s in ('l','r')])
 x=v[:,ids,:3].reshape(-1,2,16,3)
 z=Rot.from_quat(v[:,ids,3:].reshape(-1,4)).as_matrix().reshape(len(x),2,16,3,3)
 tips=x[:,:,3::3]+z[:,:,3::3,:,0]*np.array([1.,-1.])[None,:,None,None]*ends[None,:,:,None]
 fingers=np.concatenate((x[:,:,1:].reshape(len(x),2,5,3,3),tips[:,:,:,None]),3)
 return np.concatenate([x[:,:,:1],fingers.reshape(len(x),2,20,3)],2)@G,z
def bend(x):
 a=unit(np.diff(x[:,:,1:].reshape(len(x),2,5,4,3),axis=3))
 return np.degrees(np.arccos((a[:,:,:,:-1]*a[:,:,:,1:]).sum(-1).clip(-1,1)))
def local(z):
 parents=[0 if j%3==0 else j for j in range(15)]
 return z[:,:,parents].swapaxes(-1,-2)@z[:,:,1:]
def rows(k):
 key=k+'110';base=BASE/'Cases'/key
 assert load(E/(k+'-capture.json'))['sameSkeletonBytes']
 orig=base/'template.bin';assert sha(orig)==sha(B/('Side'+k)/'poses.bin')
 ref,orient=joints(orig,stream_header(T/(k+'-Source.src'))[1])
 main=dict(np.load(BASE/'Checks'/(key+'-same.npz')))
 assert abs(ref-main['ref']).max()<1.e-5
 tipMask=main['mask'][:,:,4::4]
 occ,clearB=groups(k,ref,tipMask,main['blocked'][:,:,4::4])
 out={}
 for mode in MODES:
  f=k+'-'+mode;path=D/'Cases'/f/'poses.bin';record=load(E/(f+'-ue.json'))
  assert record['checkpoint']==sha(E/'lock.json') and sha(path)==record['ue']['readback']
  assert sha(T/(f+'.src'))==record['ue']['cfg']['track']
  pred,z=joints(path,stream_header(T/(f+'.src'))[1])
  if mode=='Mono':
   assert sha(path)==sha(base/'rebound.bin')
   raw=np.load(base/'Hands.npz');v=raw['valid'];direct=raw['obs'][None]
   assert abs(main['pred'][v]-pred[v]).max()<1.e-5
  else:
   est=J/f/'solution.npz';assert sha(est)==load(E/'lock.json')['tracks'][k][mode]['estimation']['solution']
   raw=np.load(est);v=raw['valid'];direct=raw['direct']
   diff=norm(raw['xyz'][v]-pred[v])*10
   print(f,'input to engine max mm',round(float(diff.max()),5))
   assert diff.max()<.02
  assert len(v)==len(ref)and not (direct.any(0)&~v).any()
  pred[~v]=np.nan
  wristXYZ=10*(pred[:,:,0]-ref[:,:,0])
  wrist=norm(wristXYZ);tip=10*norm((pred-pred[:,:,:1])[:,:,4::4]-(ref-ref[:,:,:1])[:,:,4::4])
  world=10*norm((pred-ref)[:,:,4::4]);hinge=np.abs(bend(ref)-bend(pred))
  hit=(tip<20)&v[...,None];palm=np.degrees(np.arccos((((basis(ref)*basis(pred)).sum((-1,-2))-1)*.5).clip(-1,1)))
  q=np.degrees(Rot.from_matrix((local(orient).swapaxes(-2,-1)@local(z)).reshape(-1,3,3)).magnitude()).reshape(len(v),2,15);q[~v]=np.nan
  if mode=='Mono':assert np.array_equal(hit,main['pck'])and np.allclose(wrist[v],main['wrist'][v],atol=1.e-4)
  a=dict(ref=ref,pred=pred,valid=v,obs=direct.any(0),A=direct[0] if mode!='OnlyB' else np.zeros_like(v),B=direct[0] if mode=='OnlyB' else direct[1] if len(direct)==2 else np.zeros_like(v),wrist=wrist,wristXYZ=wristXYZ,tip=tip,world=world,hit=hit,hinge=hinge,palm=palm,rot=q,occ=occ,clearB=clearB,inside=tipMask)
  out[mode]=a
  np.savez_compressed(E/(f+'.npz'),**a)
 return out
def info(a,common):
 v=a['valid'];hit=a['hit'];occ=a['occ'];clear=a['clearB']
 def stat(x):
  x=x[np.isfinite(x)]
  return dict(n=len(x),median=round(float(np.median(x)),4),mean=round(float(np.mean(x)),4),p90=round(float(np.percentile(x,90)),4))
 def count(mask):
  sel=np.broadcast_to(mask,hit.shape);n=int(sel.sum());h=int((sel&hit).sum())
  return dict(n=n,hits=h,percent=round(100*h/n,4) if n else None)
 out=dict(frames=len(v),samples=v.size,tracked=int(v.sum()),direct=int(a['obs'].sum()),both=int((a['A']&a['B']).sum()),onlyA=int((a['A']&~a['B']).sum()),onlyB=int((~a['A']&a['B']).sum()),inferred=int((v&~a['obs']).sum()),missing=int((~v).sum()),
  allTips=count(True),sharedTips=count(common[...,None]),inside=count(a['inside']),outside=count(~a['inside']),occluded=count(occ),newLineOfSight=count(occ&clear),stillBlockedOrOutside=count(occ&~clear),clearA=count(a['inside']&~occ),wrist=stat(a['wrist']),wristCommon=stat(a['wrist'][common]),wristZ=stat(abs(a['wristXYZ'][...,2])),palm=stat(a['palm']),tipMm=stat(a['tip']),worldTipMm=stat(a['world']),hingeDeg=stat(a['hinge']),localRotationDeg=stat(a['rot']))
 out['byDigit']={d:count(np.arange(5)==i)for i,d in enumerate(DIGITS)}
 out['bySide']={s:count((np.arange(2)==i)[:,None])for i,s in enumerate('LR')}
 return out
def paired(a,b):
 def detail(mask):
  return dict(n=int(mask.sum()),gained=int((mask&~a['hit']&b['hit']).sum()),lost=int((mask&a['hit']&~b['hit']).sum()),both=int((mask&a['hit']&b['hit']).sum()))
 c=a['valid']&b['valid']
 return dict(full=detail(np.ones_like(a['hit'])),occluded=detail(a['occ']),common=detail(np.broadcast_to(c[...,None],a['hit'].shape)),commonWristCount=int(c.sum()),beforeMm=float(np.median(a['wrist'][c])),afterMm=float(np.median(b['wrist'][c])))
def main():
 data={k:rows(k)for k in M}
 data['All']={mode:{name:np.concatenate([data[k][mode][name]for k in M])for name in data[M[0]][mode]}for mode in MODES}
 results={}
 for k,group in data.items():
  common=np.logical_and.reduce([g['valid']for g in group.values()])
  results[k]={mode:info(a,common) for mode,a in group.items()}
  for mode,d in results[k].items():
   print(k,mode,'hits',d['allTips'],'occ',d['occluded'],'wrist',d['wrist']['median'],'hinge',d['hingeDeg']['mean'],'world',d['worldTipMm']['median'])
  for mode in MODES[:2]:results[k][mode+'ToDual']=paired(group[mode],group['Dual'])
 assert results['All']['Single']['allTips']['hits']==1013 and results['All']['Single']['occluded']['hits']==148 and results['All']['Single']['occluded']['n']==930
 if V==0:assert results['All']['Dual']['newLineOfSight']['n']==530
 save(E/'scores.json',results)
 with (E/'frames.csv').open('w',encoding='utf-8-sig',newline='') as file:
  w=csv.writer(file);w.writerow('motion,mode,frame,seconds,hand,observedA,observedB,active,prop_occluded,unblocked_in_B,wrist_mm,hinge_deg,hit20,thumb_mm,index_mm,middle_mm,ring_mm,pinky_mm'.split(','))
  number=lambda x:round(float(x),5) if np.isfinite(x) else ''
  for k in M:
   for mode,g in data[k].items():
    for i,h in np.ndindex(g['valid'].shape):
     w.writerow([k,mode,i,number(i/60),'LR'[h],*[int(g[x][i,h]) for x in ['A','B','valid']],int(g['occ'][i,h].sum()),int((g['occ'][i,h]&g['clearB'][i,h]).sum()),number(g['wrist'][i,h]),number(g['hinge'][i,h].mean()),int(g['hit'][i,h].sum()),*map(number,g['tip'][i,h])])
if __name__=='__main__':main()
