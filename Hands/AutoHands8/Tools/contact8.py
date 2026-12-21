"""Residual contact correction. Searches bounded, smoothly tapered whole-digit rotations.
Only accepts a change when it removes contact at a sampled time and introduces none at clear times.
Nothing in this file can select an input by name or a particular hand pose by frame number.
"""
from pathlib import Path
import numpy as np,time,sys,json,shutil
from skincheck import pairs0,run,mtx,resolve,par,per_arm,names
from separate import subset,check,rotate_digit
from depth import sample_matrices
from scipy.spatial.transform import Rotation as Rot
from fusion import norm,unit,intervals,project
from scipy.ndimage import maximum_filter1d
def twist(d,h,k,radians,pattern=(1.,.65,.35)):
 j=2+k*3
 for r,f in enumerate(pattern):
  axis=unit(d['kps'][:,h,2+4*k+r]-d['kps'][:,h,1+4*k+r])
  change=Rot.from_rotvec(axis*(f*radians)[:,None]).as_matrix()
  d['Q'][:,h,j+r]=change@d['Q'][:,h,j+r]
def masks(z,valid):
 z=np.ascontiguousarray(z,'f')
 return run(z,valid,threads=5)[:,:,0]
def allhits(a,steps):
 m,f,v=sample_matrices(a,None,steps);return masks(m,v),f
def options(j,k):
 # Palmar and radial displacements, with optional opposing motion of the contact partner.
 axes=np.array([[i,j,k]for i in (-1.,0.,1.)for j in (-1.,0.,1.)for k in (-1.,0.,1.)if abs(i)+abs(j)+abs(k)>0])
 axes=unit(axes)
 values=[]
 for i,d in enumerate(axes):
  q=np.zeros((5,3))
  if j<5:
   m=q.copy();m[j]=d;values.append(m)
   m=q.copy();m[j]=d*.8;m[k]=-d*.67;values.append(m)
   if j<4:
    m=q.copy();m[j]=d*.70;m[k]=d*.70;values.append(m)
  m=q.copy();m[k]=d;values.append(m)
  if j>=5:
   m=q.copy();m[:4]=d*.60;m[k]=d;values.append(m)
 return np.stack(values)
def timed_pose(data,k,t,ang,h,tw=None,digitID=0):
 # Evaluate a bundle of candidate rotations at an exact occlusion time.
 n=len(ang)
 ix=np.tile(np.array([k,min(k+1,len(data['P'])-1)]),n)
 w=subset(data,ix)
 for digit in np.flatnonzero(norm(ang).max((0,1))>0):
  rotate_digit(w,h,digit,ang[:,:,digit].reshape(-1,3))
 if tw is not None:twist(w,h,digitID,tw.reshape(-1))
 p,q,loc,rel=resolve(w)
 if t==0:return masks(mtx(p[::2],q[::2]),w['valid'][::2])
 quat=Rot.from_matrix(rel.reshape(-1,3,3)).as_quat().reshape(2*n,-1,4)
 qa=quat[::2];qb=quat[1::2]
 r=qa*(1.-t)+qb*t*np.where((qa*qb).sum(2,keepdims=True)<0,-1.,1.)
 P=loc[::2]*(1-t)+loc[1::2]*t
 Q=Rot.from_quat(r.reshape(-1,4)).as_matrix().reshape(n,-1,3,3)
 for j in [1,0,*range(2,per_arm),per_arm+1,per_arm,*range(per_arm+2,len(names))]:
  parent=par[j]
  if parent<0:continue
  P[:,j]=P[:,parent]+(Q[:,parent]@P[:,j,:,None])[...,0]
  Q[:,j]=Q[:,parent]@Q[:,j]
 return masks(mtx(P,Q),w['valid'][::2]&w['valid'][1::2])
def repair(m,ids,idx,hot,steps):
 h,j,_,k=pairs0[idx]
 def rank(a):return (int((a.max(1)>0).sum()),int((a>0).sum()),int(a.sum()))
 base=subset(m,ids);base['cuts']=m['cuts'][ids];fps=float(m['fps'])
 current,timeline=allhits(base,steps)
 bad=current[:,idx];active=np.flatnonzero(bad>0)
 if not len(active):return
 a=int(np.floor(np.min(timeline[active])));b=int(np.ceil(np.max(timeline[active])))
 width=max(3,int(round(.109*fps)))
 f=np.arange(len(ids))
 shape=.5+.5*np.cos(np.pi*np.clip(np.maximum(a-f,f-b)/width,0,1))
 if ids[0]>0 and m['valid'][ids[0]-1,h] and not m['cuts'][ids[0]]:shape[0]=0
 if ids[-1]+1<len(m['P'])and m['valid'][ids[-1]+1,h] and not m['cuts'][ids[-1]+1]:shape[-1]=0
 g=slice(h*28,h*28+28);existing=m['digitDelta'][ids,h]
 bank=options(j,k)
 winner=None;pre=rank(current);best=(*pre,0.)
 orig=norm(project(base['kps'][:,h,4::4],m['focal'],m['size'])-m['image'][ids,h,4::4])
 reps=active[np.argsort(-bad[active])][:min(3,len(active))]
 # Eliminate directions at worst poses. Full sweep all remaining geometric contenders.
 for amplitude,roll in [(x,False)for x in (.009,.018,.032,.055,.079,.11,.145,.186,.234,.28)]+[(x,True)for x in (.032,.059,.093,.13,.16,.20)]:
  if roll:
   torsion=np.array([-.24,-.174,-.095,.095,.174,.24])
   candidate=np.tile(bank,(len(torsion),1,1))*amplitude
   twist0=np.repeat(torsion,len(bank))
  else:
   candidate=bank*amplitude;twist0=np.zeros(len(candidate))
  within=norm(existing[None]+candidate[:,None]*shape[None,:,None,None]).max((1,2))<.315
  candidate=candidate[within];twist0=twist0[within]
  for p in reps:
   if not len(candidate):break
   fr=timeline[p];a0=int(fr);b0=min(a0+1,len(ids)-1)
   tested=timed_pose(base,a0,fr%1,candidate[:,None]*shape[[a0,b0]][None,:,None,None],h,twist0[:,None]*shape[[a0,b0]],k)
   good=(tested[:,idx]==0)&(tested[:,:56].sum(1)<=current[p,:56].sum()-current[p,idx])&(tested[:,56:].sum(1)<=current[p,56:].sum())
   candidate=candidate[good];twist0=twist0[good]
  if not len(candidate):continue
  survivors=[]
  for choice,swivel in zip(candidate,twist0):
   trial=subset(base,np.arange(len(ids)));trial['cuts']=base['cuts']
   delta=choice[None]*shape[:,None,None]
   for z in np.flatnonzero(norm(choice)>0):rotate_digit(trial,h,z,delta[:,z])
   if swivel:twist(trial,h,k,shape*swivel)
   disp=norm(trial['kps'][:,h]-base['kps'][:,h])
   if disp.max()>1.43:continue
   pix=norm(project(trial['kps'][:,h,4::4],m['focal'],m['size'])-m['image'][ids,h,4::4])
   cost=np.mean(np.maximum(0.,pix-orig)**2)+np.mean(disp*disp)*240+80*swivel**2
   survivors.append((cost,trial,delta,swivel))
  for cost,trial,delta,swivel in sorted(survivors,key=lambda v:v[0])[:10]:
   result,_=allhits(trial,steps)
   if ((result>0)&(current==0)).any():continue
   score=(*rank(result),float(cost))
   if score<best:
    best=score;winner=(trial,delta,swivel)
   if not best[0]:break
  if not best[0]:break
 if winner is not None:
  tr,steps0,swivel=winner
  for q in ('P','Q','kps'):m[q][ids,h]=tr[q][:,h]
  m['digitDelta'][ids,h]+=steps0
  return dict(start=int(ids[0]),stop=int(ids[-1]+1),hand=int(h),id=int(idx),before=pre[0],after=best[0],axialDegrees=float(np.degrees(swivel)),maxTurnDegrees=float(np.degrees(norm(steps0).max())),maxMm=float(10*norm(tr['kps'][:,h]-base['kps'][:,h]).max()))
def revise(work,src='delivery',end='refined',steps=8):
 work=Path(work);m=dict(np.load(work/(src+'.npz')));start=time.time()
 tests=json.loads((work/(src+'-between.json')).read_text())['intersections']
 n=len(m['P']);r=max(4,round(.135*float(m['fps'])));report=[]
 for idx in sorted({p for i,t,p,count in tests if p<56}):
  h=pairs0[idx,0];hits=np.zeros(n,bool)
  for i,t,p,c in tests:
   if p==idx:hits[i:i+1+(t>0)]=True
  segments=maximum_filter1d(hits,size=r*2+1,mode='constant')&m['valid'][:,h]
  for a,b in intervals(segments,m['cuts']):
   if not hits[a:b].any()or b-a<2 or b-a>260:continue
   note=repair(m,np.arange(a,b),idx,hits,steps)
   if note:report.append(note);print('ARTICULATION',note,flush=True)
 if report:
  m['surfaceDeltaMm']=norm(m['kps']-np.load(work/'motion.npz')['kps'])*10
  m['intersections']=check(m).sum(1)
  m['review']=np.maximum.reduce([(m['intersections']>0).astype(float),np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
  np.savez(work/(end+'.npz'),**m)
 else:shutil.copyfile(work/(src+'.npz'),work/(end+'.npz'))
 (work/(end+'-articulation.json')).write_text(json.dumps(dict(changes=report,seconds=time.time()-start),indent=2))
 print('DIGIT CHECK',len(report),int((m['intersections']>0).sum()),flush=True)
if __name__=='__main__':revise(*sys.argv[1:])