"""Post-claim accuracy check, on visible and covered subsets. No network access."""
from independent import *
from score import target,read,tips
from fusion import norm
from joints import map_joints
from skeleton import bones,unit
def read_ref():
 jobs=json.loads((B/'heldout_screen.json').read_text());points=[]
 for spec in jobs['source']:
  x,u,c,K=target(B/'unseen'/(spec['name']+'.hdf5'))
  s=slice(spec['start'],spec['start']+spec['count'])
  points.append((x[s],u[s],c[s]))
 return [np.concatenate(a) for a in zip(*points)]
def evaluate():
 lock=json.loads((R/'Check/heldout_lock.json').read_text())
 assert lock['files']==snapshot()
 base=R/'Runs/Screen';d=base/'Selected'
 state=json.loads((R/'Check/heldout_end.json').read_text())
 assert sha(d/'Tracked/fusion.npz')==state['motion']
 p,u,c=read_ref();rects=np.load(B/'heldout_panel.npy')
 show=((u>=0)&(u<np.array([1920,1080]))).all(-1)&(p[...,2]>.05)&(c>=.5)
 ref=show[:,:,0]&(show.sum(-1)>=8)
 vt=ref[...,None]&show[:,:,tips]
 covered=np.zeros_like(show)
 for i,poly in enumerate(rects):
  if (poly==-1).all():continue
  for j in range(2):
   covered[i,j]=np.array([cv2.pointPolygonTest(poly.astype(np.float32),tuple(q.astype('f')),True)>4. for q in u[i,j]])
 masks=dict(all=vt,covered=vt&covered[:,:,tips],wristCovered=vt&covered[:,:,tips]&covered[:,:,:1],wristVisible=vt&covered[:,:,tips]&~covered[:,:,:1],clear=vt&((rects==-1).all((1,2)))[:,None,None])
 out={}
 for method,path in [('original',base),('old_convention',base),('inference',d/'Active'),('final',d/'Tracked')]:
  y,v,obs,ok,conf,data=read(path/'fusion.npz')
  if method=='old_convention':y=map_joints(y,np.load(R/'Assets/align.npz')['weights'])
  err=1000*norm((y-y[:,:,:1])-(p-p[:,:,:1]))[:,:,tips]
  active={}
  for tag,m in masks.items():
   n=int(m.sum());direct=m&obs[...,None];anywhere=m&ok[...,None]
   valid=err[anywhere]
   active[tag]=dict(count=n,directlyTracked=int(direct.sum()),coveredByEstimate=int((anywhere&~direct).sum()),hitsDirect=int((direct&(err<20.)).sum()),hitsTotal=int((anywhere&(err<20.)).sum()),directPercent=round(float((direct&(err<20.)).sum())/max(n,1)*100,3),completedPercent=round(float((anywhere&(err<20.)).sum())/max(n,1)*100,3),medianMm=round(float(np.median(valid)),3)if len(valid)else None)
  print(method,active['covered'])
  out[method]=active
 (R/'Check/final_mask_test.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':evaluate()