"""Secondary timing, calibration count and rigidity sensitivity checks. Do not feed results into the estimator."""
from evaluate import *
from track import mismatch,inv,solve_frame,read,register
import types
def shifted(h,offset):
 # The returned array at i carries the source image from i+offset, without wraparound.
 t=np.arange(len(h));r=np.full_like(h,np.nan);v=(t+offset>=0)&(t+offset<len(h))
 r[v]=h[t[v]+offset]
 return r
def search(a,b):
 # Estimate lag by disagreement between two independently observed pose series.
 # No reference views, target animation or selected hand frame is accessed.
 scores=[];counts=[]
 for lag in range(-8,9):
  x=err(shifted(b,lag),a) if np.isfinite(a).all()else None
  if x is None:
   pair=shifted(b,lag)
   ok=np.isfinite(a[:,0,0])&np.isfinite(pair[:,0,0])
   x=err(pair[ok],a[ok])
  v=x[np.isfinite(x[:,2]),2]
  scores.append(float(np.median(v))if len(v)>=15 else None);counts.append(len(v))
 if not any(x is not None for x in scores):return None
 return dict(lag=int(np.nanargmin(np.asarray(scores,float)))-8,curve=scores,counts=counts)
def sync():
 out={}
 for clip in SCENES[1:]:
  d=get(clip);a=d['wall'];b=d['cap']
  trials=[]
  for injected in [-4,-2,-1,0,1,2,4]:
   q=search(a,shifted(b,-injected))
   trials.append(dict(shift=injected,residual=q['lag']-injected,**q))
  other=next(k for k in M if k!=clip);wrong=get(other)['cap'];n=min(len(wrong),len(a))
  test=search(a[:n],wrong[:n])
  out[clip]=dict(trials=trials,wrong=test)
  print('lag',clip,[i['residual'] for i in trials],min(trials[3]['curve']),min(test['curve']))
 return out
def rig():
 out={}
 for ang,mm in [(0,0),(0,10),(2,0),(5,0)]:
  errs=[];reject=[];available=[]
  z=pose(Rot.from_euler('y',ang,degrees=True).as_matrix(),[mm/10,0.,0.])
  for k in SCENES[1:]:
   d=get(k);a=d['wall'];b=d['cap']@z;gt=truth(k)
   valid=np.isfinite(a[:,0,0])&np.isfinite(b[:,0,0])
   both=err(b[valid],a[valid]);reject.extend((both[:,0]>20)|(both[:,1]>3))
   errs.extend(err(b,gt)[:,2])
   available.extend(np.isfinite(b[:,0,0])&~np.isfinite(a[:,0,0]))
  out[f'angle{ang}-mm{mm}']=dict(eligible=len(reject),rejected=int(sum(reject)),singleB=int(sum(available)),capOnlyProbe=metrics(np.asarray(errs)))
  print('rig',ang,mm,sum(reject),len(reject),out[f'angle{ang}-mm{mm}']['capOnlyProbe']['median'])
 return out
def countcheck():
 # Take random subsets of usable setup pairs. Use unchanged register() with a restricted frame reader.
 w=3840;rows={cam:read('Setup',cam,w)for cam in 'AB'}
 eligible=[i for i in range(len(rows['A'])) if all(solve_frame(rows[cam][i],cam,w)for cam in 'AB')]
 test={cam:[solve_frame(r,cam,w) for k in M for r in read(k,cam,w)]for cam in 'AB'}
 gt=np.concatenate([truth(k)for k in M]);out={}
 for n in [8,16,24,len(eligible)]:
  rng=np.random.default_rng(1222+n);trials=[]
  for j in range(20 if n<len(eligible)else 1):
   ids=sorted(map(int,rng.choice(eligible,n,replace=False)))
   def subset(k,c,w):
    assert k=='Setup'
    return [rows[c][i]for i in ids]
   part=types.FunctionType(register.__code__,{**register.__globals__,'read':subset,'print':lambda *a:None})
   x,y,_=part(w)
   a=np.stack([y@inv(item[0])if item else np.full((4,4),np.nan)for item in test['A']])
   b=np.stack([item[0]@x if item else np.full((4,4),np.nan)for item in test['B']])
   trials.append(dict(poses=ids,wall=float(np.nanmedian(err(a,gt)[:,2])),cap=float(np.nanmedian(err(b,gt)[:,2]))))
  out[n]={k:metrics(np.array([x[k]for x in trials]))for k in ['wall','cap']}
  out[n]['trials']=trials
  print('n',n,'room',out[n]['wall'],'cap',out[n]['cap'])
 return out
if __name__=='__main__':
 save(E/'sensitivity.json',dict(sync=sync(),mount=rig(),setup=countcheck()))

