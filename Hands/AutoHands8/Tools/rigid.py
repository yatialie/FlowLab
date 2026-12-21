"""Rigid bimanual discrimination. Accept only shorter nonpenetrating motions with bounded image drift."""
from clearance import *
from separate import check
from stages import step
import shutil
def cost_filter(local,ask,envelope,focal,wh,fps,limit,screen_limit=.0175,total_limit=.023):
 # Evaluate the relative offset with equal and opposite moves in camera coordinates.
 # This leaves the interaction centre fixed. No offset touches a joint rotation.
 kp=local['kps'][:,:,::4].astype(float);hand=local['handDelta']
 original=project(kp,focal,wh);target=local['image'][:,:,::4]
 plain=project(kp-hand[:,:,None],focal,wh)
 before=norm(original-plain);prior=norm(original-target)
 sign=np.array([.5,-.5])[None,None,:,None]
 ranked=[]
 for a in range(0,len(ask),96):
  delta=ask[a:a+96,None,None,:]*envelope[None,:,None,None]*sign
  q=kp[None]+delta[:,:,:,None,:]
  dmove=delta+hand
  p=project(q,focal,wh)
  mad=norm(p-original);loss=norm(p-target);drift=norm(p-plain)
  safe=(q[...,2].min((1,2,3))>.5)
  safe&=(norm(dmove)-np.maximum(norm(hand),limit)).max((1,2))<1.e-5
  safe&=(drift-np.maximum(before,total_limit*wh[0])).max((1,2,3))<.05
  safe&=(mad.max((1,2,3))<screen_limit*wh[0])
  safe&=(norm(np.diff(delta,axis=1)).max((1,2))*fps<44.)
  safe&=(norm(np.diff(delta,n=2,axis=1)).max((1,2))*fps**2<1010.)
  # One mm of movement on the model and 1/1400 of the screen width have comparable costs.
  unitpx=1400./wh[0]
  robust=np.nan_to_num(loss**2-prior**2,nan=0.).clip(-16,400)
  score=(unitpx**2*(mad**2+.45*robust)).mean((1,2,3))+.065*unitpx**2*mad.max((1,2,3))**2
  score+=23.*np.mean(norm(delta)**2,axis=(1,2)) + .85*norm(dmove).max((1,2))**2
  safe&=np.isfinite(score)
  ranked.extend(zip(score[safe],np.flatnonzero(safe)+a))
 return np.array([idx for score,idx in sorted(ranked)],int)
def refine(m,a,b,envelope,steps,limit):
 local=localize(m,a,b);z,f,ok=sample_matrices(local,None,steps)
 cur=collisions(z,ok);idx=np.flatnonzero(cur>0)
 if not idx.size:return
 centre=local['kps'][:,:,::4].mean(2);dirs=directions(centre)
 amplitudes=np.array([.042,.067,.103,.155,.226,.31,.42,.55,.73,.94,1.17,1.43,1.72,2.05,2.44,2.89,3.4,4.,4.68,5.45,6.3,7.1,8.1])
 ask=(dirs[None]*amplitudes[:,None,None]).reshape(-1,3)
 y=np.interp(f,np.arange(b-a),envelope)
 # Discard candidates that cannot solve the worst contacts. Check the zero offset against the independent checker.
 reps=idx[np.argsort(cur[idx])[::-1][:min(6,len(idx))]]
 test=query(z[reps],np.r_[np.zeros((1,3)),ask],y[reps])
 assert np.all(test[:,0]),'inconsistent reference collision'
 ask=ask[(test[:,1:]==0).all(0)]
 if len(ask)==0:return
 order=cost_filter(local,ask,envelope,float(m['focal']),m['size'],float(m['fps']),limit)
 if not order.size:return
 # Re-test a constricted clearance and a slight expansion to avoid sampling precision artifacts.
 alive=ok.all(1);z0=z[alive];profile=y[alive];fps=float(m['fps'])
 for pos in range(0,len(order),48):
  ids=order[pos:pos+48]
  cand=ask[ids]
  margin=np.minimum(.075,.007/np.maximum(norm(cand),1.e-6))[:,None]
  q=query(z0,np.concatenate([cand*(1-margin),cand,cand*(1+margin)]),profile)
  feasible=np.flatnonzero((q.reshape(len(z0),3,len(ids))==0).all((0,1)))
  for id0 in feasible:
   v=cand[id0];delta=v*envelope[:,None,None]*np.array([.5,-.5])[None,:,None]
   trial=localize(m,a,b)
   trial['P']+=delta[:,:,None,:];trial['kps']+=delta[:,:,None,:];trial['handDelta']+=delta
   # Replay the actual float32 transforms through the production checker before committing.
   z1,f1,ok1=sample_matrices(trial,None,steps)
   if collisions(z1,ok1).any():continue
   pix=project(trial['kps'][:,:,4::4],m['focal'],m['size'])-project(local['kps'][:,:,4::4],m['focal'],m['size'])
   out=dict(begin=int(a),end=int(b),priorSamples=int(len(idx)),afterSamples=0,peakPerHandMm=float(5*norm(v)),peakTipStepPx=float(norm(pix).max()),rmsTipStepPx=float(np.sqrt(np.mean(norm(pix)**2))),translationCm=v.tolist())
   for field in ('P','kps','handDelta'):m[field][a:b]=trial[field]
   return out
def improve(folder,input_key='final',out='clear',steps=8,limit=4.35):
 folder=Path(folder);t=time.time()
 m=dict(np.load(folder/(input_key+'.npz')));original=m['kps'].copy();beforeQA=read_json(folder/(input_key+'-between.json'))
 issues=beforeQA['intersections'];report=[];called=0
 for a,b,envelope in windows(m,issues):
  called+=1
  d=refine(m,a,b,envelope,steps,limit)
  if d:
   report.append(d);print('cleared',a,b,round(d['peakPerHandMm'],3),'mm, max px',round(d['peakTipStepPx'],3),flush=True)
  else:print('kept',a,b,flush=True)
 counts=check(m);m['intersections']=counts.sum(1)
 m['surfaceDeltaMm']=norm(m['kps']-np.load(folder/'motion.npz')['kps'])*10.
 m['review']=np.maximum.reduce([(m['intersections']>0).astype(float),np.minimum(.96,norm(m['handDelta']).max(1)/1.65),np.minimum(.96,norm(m['digitDelta']).max((1,2))/.185)])
 m['clearanceSec']=time.time()-t
 dif=norm(m['kps']-original)
 record=dict(seconds=m['clearanceSec'],priorSamples=beforeQA['samples'],remainingFrames=int(np.sum(m['intersections']>0)),steps=steps,windows=called,applied=report,peakOverallMm=float(m['surfaceDeltaMm'].max()),peakStageMm=float(10*dif.max()))
 (folder/(out+'-rigid.json')).write_text(json.dumps(record,indent=2))
 np.savez(folder/(out+'.npz'),**m)
 print('CLEARANCE',called,len(report),'remaining frames',record['remainingFrames'],'max mm',record['peakOverallMm'],'seconds',round(m['clearanceSec'],1),flush=True)
 return record
if __name__=='__main__':improve(*sys.argv[1:])