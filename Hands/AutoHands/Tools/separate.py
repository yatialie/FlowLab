"""Bounded surface projection for arbitrary input. Uses only skinned poses and time.
Do not let hidden or missing hands push visible hands around. Never warp individual bones.
"""
from skincheck import *
from fusion import intervals,runs,unit
from scipy.ndimage import gaussian_filter1d as gauss,maximum_filter1d
def check(m):
 p,q,_,_=resolve(m)
 return run(mtx(p,q),m['valid'],threads=4)[:,:,0]
def subset(m,ids):
 return {k:m[k][ids].copy() for k in ('P','Q','valid','kps')}
def envelope(a,ok,cuts,fps):
 # Nonnegative smooth upper envelope of a requested clearance. No cross-cut blending.
 y=np.zeros_like(a)
 for i,j in intervals(ok,cuts):
  x=a[i:j];sigma=max(.75,.073*fps)
  spread=np.zeros_like(x)
  for k in range(1,min(len(x),int(np.ceil(sigma*3.2))+1)):
   g=np.exp(-.5*(k/sigma)**2)
   spread[k:]=np.maximum(spread[k:],g*x[:-k])
   spread[:-k]=np.maximum(spread[:-k],g*x[k:])
  y[i:j]=np.maximum(x,gauss(np.maximum(x,spread),sigma*.57,axis=0,mode='nearest'))
 return y
def rotate_digit(d,h,j,delta):
 B=d['Q'][:,h,0]*xflips[h]
 rot=B@Rot.from_rotvec(delta).as_matrix()@B.transpose(0,2,1)
 start=2+3*j;k=1+4*j
 piv=d['P'][:,h,start:start+1].copy()
 d['Q'][:,h,start:start+3]=rot[:,None]@d['Q'][:,h,start:start+3]
 for key,j0,j1 in [('P',start,start+3),('kps',k,k+4)]:
  v=d[key][:,h,j0:j1];v[:]=piv+(v-piv)@rot.transpose(0,2,1)
def separate_self(m,hits):
 n=len(hits);fps=float(m['fps']);cuts=m['cuts']
 correction=np.zeros((n,2,5,3))
 for h in (0,1):
  for idx in np.where((hits[:,h*28:h*28+28]>0).any(0))[0]+h*28:
   _,j,_,k=pairs0[idx]
   failing=hits[:,idx]>0
   ids=np.flatnonzero(failing)
   if j==4 or (j>=5 and k==4):movers=[(4,np.array([.12,0.,1.]))]
   elif j<4:movers=[(k,np.array([.58,0.,0.])),(j,np.array([-.58,0.,0.]))]
   else:movers=[(k,np.array([0.,0.,-1.]))]
   choice=np.zeros(n)
   for amount in (.012,.026,.044,.067,.093,.125,.153):
    if len(ids)==0:break
    test=subset(m,ids)
    for dig,direction in movers:rotate_digit(test,h,dig,np.tile(direction*amount,(len(ids),1)))
    test['valid'][:,1-h]=False
    count=check(test)[:,h*28:h*28+28]
    safe=(count[:,idx-h*28]==0)&(count.sum(1)<=(hits[ids,h*28:h*28+28].sum(1)-hits[ids,idx]))
    choice[ids[safe]]=amount+.011
    ids=ids[~safe]
   local=envelope(choice,m['valid'][:,h],cuts,fps)
   for dig,direction in movers:
    delta=local[:,None]*direction
    rotate_digit(m,h,dig,delta);correction[:,h,dig]+=delta
 return correction
def translate(m,vec):
 m['P']+=vec[:,:,None];m['kps']+=vec[:,:,None]
def separate_hands(m,hits):
 n=len(hits);fps=float(m['fps']);cuts=m['cuts'];both=m['valid'].all(1)
 selected=hits[:,56:].sum(-1)>0
 # Candidate translations follow camera rays, minimizing visible finger displacement.
 directed=unit(m['kps'][:,:,[0,4,8,12,16,20]].mean(2))
 directed[:,1]*=-1.
 costs=np.full((n,2),3.1)
 for i,sign in enumerate((1.,-1.)):
  ids=np.flatnonzero(selected)
  for radius in [.065,.13,.21,.31,.43,.57,.74,.94,1.17,1.43,1.73,2.05,2.39]:
   if not len(ids):break
   data=subset(m,ids)
   translate(data,directed[ids]*(radius*sign))
   success=check(data)[:,56:].sum(-1)==0
   costs[ids[success],i]=radius+.096
   ids=ids[~success]
 choose=np.zeros(n)
 # One order per connected crossing, picked by the smallest displacements over the interval.
 seg=maximum_filter1d(selected,size=max(3,round(.30*fps)),mode='constant')&both
 for l,r in intervals(seg,cuts):
  chosen=np.where(selected[l:r])[0]+l
  if not len(chosen):continue
  c=(costs[chosen]**2).sum(0)
  side=int(c.argmin());best=costs[chosen,side]
  choose[chosen]=np.where(best<3.,best,0)*(1.-2.*side)
 full=envelope(np.maximum(0,choose),both,cuts,fps)-envelope(np.maximum(0,-choose),both,cuts,fps)
 vec=directed*full[:,None,None]
 translate(m,vec)
 return vec
def project_mesh(m):
 initial=check(m);base=m['kps'].copy()
 m['digitDelta']=np.zeros((len(initial),2,5,3))
 m['handDelta']=np.zeros((len(initial),2,3))
 count=initial.copy();print('Mesh',int((count.sum(-1)>0).sum()),'frames with surface contacts',flush=True)
 for turn in range(2):
  prior={k:m[k].copy() for k in ("P","Q","kps","digitDelta","handDelta")};before=count.copy()
  if count[:,:56].any():
   delta=separate_self(m,count);m['digitDelta']+=delta
   count=check(m)
  if count[:,56:].any():
   v=separate_hands(m,count);m['handDelta']+=v
   count=check(m)
  # Never trade a clean interval for more intersections. Roll back a divergent
  # projection rather than allowing arbitrary drift on a difficult occlusion.
  if (norm(m['digitDelta']).max()>.31 or norm(m['handDelta']).max()>3.1 or
      ((count.sum(-1)>0).sum(),int(count.sum()))>=((before.sum(-1)>0).sum(),int(before.sum()))):
   m.update(prior);count=before;break
  if not count.any():break
 m['priorIntersections']=initial.sum(1)
 m['intersections']=count.sum(1)
 m['review']=np.maximum.reduce([(count.sum(-1)>0).astype(float),np.clip(norm(m['handDelta']).max(1)/1.65,0,.96),np.clip(norm(m['digitDelta']).max((1,2))/.185,0,.96)])
 m['surfaceDeltaMm']=norm(m['kps']-base)*10
 print('New intersections',np.sum(count.sum(-1)>0),'max translation',norm(m['handDelta']).max(),'max correction at tip (mm)',m['surfaceDeltaMm'].max())
 return m
def main(dest,src='motion',name='play'):
 dest=Path(dest);t=time.time()
 m=project_mesh(dict(np.load(dest/(src+'.npz'))))
 m['meshSec']=time.time()-t
 np.savez(dest/(name+'.npz'),**m)
 print('Projection',name,'took',round(time.time()-t,2))
if __name__=='__main__':main(*sys.argv[1:])
