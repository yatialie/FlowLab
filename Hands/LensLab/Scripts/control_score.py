from same import *
from films import pair,verify
def analysis():
 mask=load(Q/'control.json')
 assert mask['comparison']==sha(E/'Rebound.json')
 result={}
 for kind in (*MOVES,'Both'):
  choose=MOVES if kind=='Both'else [kind]
  data={}
  for variant in ('','Bare'):
   frames=[same_read(k,110,variant)for k in choose]
   data[variant]={n:np.concatenate([a[n]for a in frames])for n in frames[0]}
  full=(data['']['mask'][:,:,4::4]&data['']['blocked'][:,:,4::4])
  unmasked=data['']['mask'][:,:,4::4]&~full
  common=(data['']['valid']&data['Bare']['valid'])[...,None]
  rows={}
  for v,a in data.items():
   rows[v or 'normal']=dict(originallyBlocked=tipstats(a,full),originallyClear=tipstats(a,unmasked),originallyBlockedShared=tipstats(a,full&common),originallyClearShared=tipstats(a,unmasked&common),everyTip=tipstats(a,np.ones_like(full)),hinge=stat(a['hinge']),miss=int(a['miss'].sum()),tracked=int(a['valid'].sum()))
   print(kind,v or 'normal',rows[v or 'normal']['everyTip']['hitPct'],rows[v or 'normal']['originallyBlocked']['hitPct'],rows[v or 'normal']['originallyClear']['hitPct'],flush=True)
  result[kind]=rows
 store(E/'ItemTest.json',dict(plan=mask,measured=now(),rows=result))
 for k in MOVES:
  key='Bare'+k+'110';dest=D/'Cases'/key
  cp(B/('Aligned'+key)/'poses.bin',dest/'rebound.bin')
  cp(B/('Aligned'+key)/'complete.json',dest/'rebound.json')
  cp(B/key/'complete.json',dest/'native.json')
  cp(B/key/'poses.bin',dest/'template.bin')
  assert sha(dest/'template.bin')==sha(D/'Cases'/(k+'110')/'template.bin')
  store(E/(key+'-result.json'),score(same_read(k,110,'Bare')))
  np.savez_compressed(E/(key+'-same.npz'),**same_read(k,110,'Bare'))
  pair('Bare'+k,110);verify('Bare'+k,110)
if __name__=='__main__':analysis()
