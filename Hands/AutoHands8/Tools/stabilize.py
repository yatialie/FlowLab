"""Version 2: solve residual self crossings over small windows, test the swept interval
between samples, and use a bounded, joint-preserving correction only when it improves geometry.
All conditions refer to kinematics, actual surface triangles, and elapsed seconds.
"""
from separate import *
from skincheck import run as testSkin
def costs(a):return (int((a>0).sum()),int(a.sum()))
def programs(j,k):
 # Small rotations in the canonical palm frame. Evaluate both ways around
 # closed fists. Fingers do not stretch and the order cannot be swapped.
 if j==4 or (j>=5 and k==4):
  return [[(4,axis)] for axis in [(0.,0.,1.),(.78,0.,.63),(1.,0.,0.),(-.69,0.,.725),(0.,1.,0.),(-1.,0.,0.)]]+(
    [[(4,(0.,1.,0.)),(k,(0.,0.,-.62))],[(4,(0.,0.,.65)),(k,(0.,0.,-.86))],[(4,(.46,.1,.20)),(k,(-.54,.0,-.52))],[(4,(.55,.0,0)),(k,(0.,0.,-.70))],[(4,(.55,.0,0)),(k,(0.,0.,.65))]] if j==4 else [])
 if j>=5:return [[(k,(0.,0.,-1.))],[(k,(0.,0.,-.7)),(k,(.55,.12,0.))]]
 return [[(k,(a*.55,b*.55,0)),(j,(-a*.55,-b*.55,0))]for a,b in [(1.,0.),(.76,.65),(.2,.98),(-.53,.85)]]+[
  [(l,((1.5-l)*.30,(1.5-l)*.46,0.))for l in range(4)],
  [(k,(0.,0.,-.45)),(j,(0.,0.,.55))],[(k,(0.,0.,.46)),(j,(0.,0.,-.52))]]
def untangle(m,counts):
 n=len(counts);fps=float(m['fps']);cuts=m['cuts'];new=counts.copy();valid=m['valid']
 for idx in np.flatnonzero(np.any(counts[:,:56]>0,axis=0)):
  h,j,_,k=pairs0[idx]
  active=(new[:,idx]>0)
  # Localize by connected intervals, without hardcoding a grip, time, or item.
  enclosing=maximum_filter1d(active,size=max(3,round(.26*fps)))&valid[:,h]
  for b,e in intervals(enclosing,cuts):
   ids=np.arange(b,e);bad=ids[active[ids]]
   if not len(bad):continue
   group=slice(28*h,28*h+28)
   old=new[ids,group];before=costs(old)
   best=(before[0],before[1],1e9);choice=None
   for policy in programs(j,k):
    clear=np.zeros(n)
    test=bad.copy()
    for amount in [.016,.039,.070,.107,.154,.212,.276]:
     if not len(test):break
     temp=subset(m,test);temp['valid'][:,1-h]=False
     for dig,axis in policy:rotate_digit(temp,h,dig,np.tile(np.array(axis)*amount,(len(test),1)))
     impact=check(temp)[:,group]
     keep=(impact[:,idx-28*h]==0)&(impact.sum(-1)<new[test,group].sum(-1))
     clear[test[keep]]=amount+.006;test=test[~keep]
    if not clear.any():continue
    clear=envelope(clear,valid[:,h],cuts,fps)
    temp=subset(m,ids)
    delta=np.zeros((len(ids),5,3))
    for dig,axis in policy:
     theta=clear[ids,None]*axis;rotate_digit(temp,h,dig,theta);delta[:,dig]+=theta
    if norm(delta+m['digitDelta'][ids,h]).max()>.305:continue
    # Prefer the least disruptive candidate based on projected tip error, no extra inter-hand collisions.
    hit=check(temp)
    if (hit[:,56:].sum(-1)>0).sum()>(new[ids,56:].sum(-1)>0).sum():continue
    pix=project(temp['kps'][:,h,4::4],float(m['focal']),m['size'])
    dif=norm(pix-m['image'][ids,h,4::4])
    rank=(*costs(hit[:,group]),float(np.mean(dif**2)+np.mean(norm(delta)**2)*125))
    if rank<best:choice=(temp,delta,hit);best=rank
   if choice is not None and best[:2]<before:
    temp,delta,hits=choice
    for key in ('kps','P','Q'):m[key][ids,h]=temp[key][:,h]
    m['digitDelta'][ids,h]+=delta;new[ids]=hits
 return new
def interpolate(m,t):
 _,_,p,q=resolve(m)
 v=m['valid'];idx=np.arange(len(p)-1)
 valid=v[1:]&v[:-1]&~m['cuts'][1:,None]
 quat=Rot.from_matrix(q.reshape(-1,3,3)).as_quat().reshape(len(q),-1,4)
 r0=quat[:-1];r1=quat[1:]
 a=(1.-t)*r0+t*r1*np.where((r0*r1).sum(-1)<0,-1.,1.)[...,None]
 P=(1.-t)*p[:-1]+t*p[1:];Q=Rot.from_quat(a.reshape(-1,4)).as_matrix().reshape(len(a),-1,3,3)
 for j in [1,0,*range(2,per_arm),per_arm+1,per_arm,*range(per_arm+2,len(names))]:
  parent=par[j]
  if parent<0:continue
  P[:,j]=P[:,parent]+(Q[:,parent]@P[:,j,:,None])[...,0];Q[:,j]=Q[:,parent]@Q[:,j]
 return mtx(P,Q),valid
def scan(m,sample):
 n=len(m['P']);out=[]
 if n<2:return []
 for t in np.arange(1,sample)/sample:
  T,v=interpolate(m,t)
  chk=testSkin(T,v,threads=4)[:,:,0]
  f,idx=np.nonzero(chk)
  out.extend([(int(i),float(t),int(k),int(chk[i,k])) for i,k in zip(f,idx)])
 return out
def sweep(m,issues):
 n=len(m['P']);fps=float(m['fps'])
 # Time-consistent depth separation for contacts that only occur between frames.
 pairs=set((i,t) for i,t,j,_ in issues if j>=56)
 if not pairs:return
 ids=np.asarray(sorted(set(i for i,_ in pairs)));current={}
 for t in sorted(set(t for _,t in pairs)):
  T,v=interpolate(m,t);current[t]=T[ids]
 dirs=unit(m['kps'][:,:,[0,4,8,12,16,20]].mean(2));dirs[:,1]*=-1.
 base=dirs@C.T
 bound=np.full((n,2),4.)
 for q,sgn in enumerate([1.,-1.]):
  pending=np.arange(len(ids))
  for amount in (.045,.105,.197,.32,.49,.71,1.08,1.5):
   if not len(pending):break
   hit=np.zeros(len(pending),bool)
   for t,mat in current.items():
    candidate=mat[pending].copy()
    v=((1.-t)*base[ids[pending]]+t*base[ids[pending]+1])*(sgn*amount)
    candidate[:,:,:,3]+=np.repeat(v,per_arm,axis=1)
    hit|=testSkin(candidate,np.ones((len(candidate),2),'i'),threads=4)[:,56:,0].sum(1)>0
   bound[ids[pending[~hit]],q]=amount+.042;pending=pending[hit]
 value=np.zeros(n)
 active=np.zeros(n,bool);active[ids]=True
 for b,e in intervals(maximum_filter1d(active,size=max(3,round(.30*fps)))&m['valid'].all(1),m['cuts']):
  sel=ids[(ids>=b)&(ids<e)]
  if not len(sel):continue
  k=int(np.argmin((bound[sel]**2).sum(0)))
  for i in sel:
   if bound[i,k]<3:
    value[i:i+2]=(1-2*k)*np.maximum(abs(value[i:i+2]),bound[i,k])
 mask=m['valid'].all(1)
 signal=envelope(value.clip(0),mask,m['cuts'],fps)-envelope((-value).clip(0),mask,m['cuts'],fps)
 change=dirs*signal[:,None,None]
 if norm(m['handDelta']+change).max()>3.2:return
 translate(m,change);m['handDelta']+=change
def temporal_self(m,issues,steps):
 # If a continuous hinge arc clips another digit *between* clean samples,
 # apply the same small joint displacement to the interval and both endpoints.
 # Reject it if it introduces any new intersection or exceeds the angular budget.
 n=len(m['P']);fps=float(m['fps'])
 for idx in sorted(set(int(k) for _,_,k,_ in issues if k<56)):
  h,j,_,k=pairs0[idx];active=np.zeros(n)
  for i,alpha,pair,_ in issues:
   if pair==idx:active[i:i+2]=1.
  if not active.any():continue
  delta=envelope(active,m['valid'][:,h],m['cuts'],fps)
  affected=np.where(delta>0)[0]
  checkidx=np.unique(np.clip((affected[:,None]+[-1,0,1]).ravel(),0,n-1))
  whole=subset(m,checkidx);whole['cuts']=m['cuts'][checkidx].copy()
  whole['cuts'][1:]|=np.diff(checkidx)>1
  baseline=check(whole)
  old=scan(whole,steps)
  for magnitude in [.007,.018,.039,.069]:
   accepted=False
   for policy in programs(j,k):
    temp=subset(m,checkidx);temp['cuts']=whole['cuts'];deltas=np.zeros((len(checkidx),5,3))
    for dig,axis in policy:
     angle=delta[checkidx,None]*np.asarray(axis)*magnitude;rotate_digit(temp,h,dig,angle);deltas[:,dig]+=angle
    if norm(m['digitDelta'][checkidx,h]+deltas).max()>.305:continue
    if np.any(check(temp)>baseline):continue
    trial=scan(temp,steps)
    if len(trial)>=len(old) or any(item[2]==idx for item in trial):continue
    for key in ('P','Q','kps'):m[key][checkidx,h]=temp[key][:,h]
    m['digitDelta'][checkidx,h]+=deltas
    accepted=True;break
   if accepted:break
def temporal_inter(m,issues,steps):
 # A finger can cross the other hand in a single source frame. Test the entire
 # connected neighbourhood (including endpoints), allowing the two forearms
 # to shift together. Never change endpoint signs independently.
 fps=float(m['fps']);n=len(m['P'])
 relevant=np.zeros(n)
 for idx,t,g,_ in issues:
  if g>=56:relevant[idx:idx+2]=1.
 if not relevant.any():return
 use=m['valid'].all(1)
 for b,e in intervals(maximum_filter1d(relevant,size=max(3,round(.43*fps)))>0,m['cuts']):
  if not relevant[b:e].any():continue
  ids=np.arange(max(0,b-3),min(n,e+3))
  part=subset(m,ids);part['cuts']=m['cuts'][ids]
  active=relevant[ids]
  endpoint=check(part);prior=scan(part,steps)
  if not any(k>=56 for i,alpha,k,c in prior):continue
  cost0=(len(prior),sum(ev[3] for ev in prior))
  base=unit(part['kps'][:,:,[0,4,8,12,16,20]].mean(2))
  common=unit(base.mean(1))[:,None]*np.array([1.,-1.])[None,:,None]
  ray=base.copy();ray[:,1]*=-1.
  axis=np.zeros_like(ray);axis[:,:,2]=[1.,-1.]
  best=None;cost=cost0
  for mv in [.05,.13,.245,.41,.64,.93,1.27,1.58]:
   if cost[0]==0:break
   for heading in (ray,common,axis):
    if cost[0]==0:break
    for sgn in [-1.,1.]:
     if cost[0]==0:break
     for sigma in (.048,.098):
      shape=envelope(active,use[ids],part['cuts'],fps*sigma/.061)
      u=heading*(sgn*mv)*shape[:,None,None]
      if norm(m['handDelta'][ids]+u).max()>3.10:continue
      temp=subset(m,ids);temp['cuts']=part['cuts'];translate(temp,u)
      if np.any(check(temp)>endpoint):continue
      after=scan(temp,steps);sc=(len(after),sum(ev[3] for ev in after))
      if sc<cost:cost=sc;best=u
      if sc[0]==0:break
  if best is not None:
   m['P'][ids]+=best[:,:,None];m['kps'][ids]+=best[:,:,None];m['handDelta'][ids]+=best

def finalize(folder,src='play',out='final',steps=4):
 folder=Path(folder);m=dict(np.load(folder/(src+'.npz')));start=time.time()
 base=m['kps'].copy()
 counts=check(m);original=counts.copy()
 for attempt in range(2):
  if not counts[:,:56].any():break
  updated=untangle(m,counts)
  if costs(updated)>=costs(counts):break
  counts=updated
 print('review self',costs(original),costs(counts),flush=True)
 cache=folder/(src+'-between.json')
 if cache.exists() and not np.any(counts!=original):issues=json.loads(cache.read_text())['intersections']
 else:issues=scan(m,steps)
 if any(k>=56 for _,_,k,_ in issues):
  cp={k:m[k].copy() for k in ['P','kps','handDelta']};sweep(m,issues)
  newer=check(m)
  if costs(newer)<=costs(counts):
   trial=scan(m,steps)
   if (len(trial),sum(x[3] for x in trial))<(len(issues),sum(x[3] for x in issues)):counts=newer;issues=trial
   else:m.update(cp)
  else:m.update(cp)
 if any(k>=56 for _,_,k,_ in issues) and not counts[:,56:].any():
  temporal_inter(m,issues,steps);counts=check(m)
 if any(k<56 for _,_,k,_ in issues) and not counts[:,:56].any():
  temporal_self(m,issues,steps);counts=check(m)
 m['intersections']=counts.sum(1)
 m['review']=np.maximum.reduce([(counts.sum(-1)>0).astype(float),np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
 originalfile=folder/'motion.npz'
 if originalfile.exists():m['surfaceDeltaMm']=norm(m['kps']-np.load(originalfile)['kps'])*10.
 m['extraSec']=time.time()-start
 np.savez(folder/(out+'.npz'),**m)
 print('refined by surface solver',len(m['P']),'left',int((counts.max(1)>0).sum()),'subsample flags before local checks',len(issues),'sec',round(time.time()-start,2),flush=True)
if __name__=='__main__':finalize(*sys.argv[1:])