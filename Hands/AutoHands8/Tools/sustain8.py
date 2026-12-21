"""Self-contained additional visibility stage for genuinely extended interruptions.
Only transport between confirmed poses if the RGB evidence shows another surface there.
No clock value, game type, test geometry or evaluation labels are accessible to this stage.
"""
from pathlib import Path
from bridge8 import fill,angle,runs,intervals
from fusion import norm,unit
from joints import basis
from outside8 import evaluate as corrected_samples
from veil8 import image_bank,assess
from record import sha
import numpy as np,sys,json,os
def evidence(src,root):
 root=Path(root);d=dict(np.load(root/'carried.npz'))
 tmp,detail=corrected_samples(src,d)
 patches=image_bank(src,root)
 support,events=assess(patches,d)
 np.save(root/'extended_test.npy',tmp);np.save(root/'replacement.npy',support)
 (root/'extended_test.json').write_text(json.dumps(detail))
 (root/'replacement.json').write_text(json.dumps(events))
def adopt(d,root):
 root=Path(root);n=len(d['valid']);fps=float(d['fps']);tr=d['confidence'].mean(-1)
 prior=d['valid'].copy()
 lamp=np.load(root/'extended_test.npy');strong=np.load(root/'replacement.npy')
 # Only a genuine track on each side of a coherent temporary obstruction can qualify.
 history=[];new=np.zeros_like(prior)
 # Re-use an independent scratch space. Each fill reads only its original two endpoints
 # and their observed neighbours. New estimates never become anchor observations.
 if 'actor_xyz' in d:
  target={k:d[k].copy() for k in ('actor_xyz','uv','obs','valid','risk','fingers','touch','score','source','confidence','interpolated','cuts','fps','size','focal','temporal_refit','borrowed')}
  target['xyz']=target.pop('actor_xyz')
 hints=tr.copy()
 hints[d['before_evidence']]=np.maximum(.06,hints[d['before_evidence']])
 for h in (0,1):
  for a,b in runs(~prior[:,h]):
   if a<2 or b>=n-1 or d['cuts'][a:b+1].any():continue
   verifyA=lamp[a:b,h].min(initial=1.)>.35
   verifyB=strong[a:b,h].min(initial=1.)>.0
   if not(verifyA or verifyB):continue
   # At most one short track gap. No gesture is inferred across views.
   if b-a>1.24*fps or b-a<=1:continue
   ids=np.array([a-1,b])
   v=d['uv'][ids,h]/d['size'];p=d['xyz'][ids,h]
   seen=((v>0)&(v<1)).all(-1)
   if seen.sum(-1).min()<7 or norm(p[1,0]-p[0,0])>.31:continue
   # A palm clipped to a sliver is more often leaving than staying behind a passing object.
   # Test every edge, independently of camera, scene and which hand is under test.
   if verifyB and not verifyA:
    centre=np.median(v,axis=1)
    if np.any(np.minimum(centre,1.-centre)<.060):continue
   if b-a>fps*.68:
    # During long gaps reject rapid departure and incompatible orientations.
    if norm(v[0].mean(0)-v[1].mean(0))>.29:continue
    rot=angle(*basis(d['xyz'][ids])[:,h])
    if rot>np.deg2rad(95.):continue
   good=d['obs'][ids,h];covered=d['before_evidence'][ids,h]
   if not ((good|covered).all() or (verifyB and good.any())):continue
   if not verifyB and not d['before_evidence'][[a-2,a-1,b,b+1],h].all():continue
   # A replacement and reappearance justify using the endpoint trust before occlusion filtering.
   test={k:d[k] for k in d}
   # The same motion field is transported in the fitted character frame when available.
   if 'actor_xyz' in d:
    if not fill(target,h,a,b,1.,'palm',[],hints):continue
   if fill(test,h,a,b,1.,'palm',history,hints):
    if 'actor_xyz' in d:d['actor_xyz'][a:b,h]=target['xyz'][a:b,h]
    new[a:b,h]=True
 d['extended_occlusion']=new;d['border_fill']|=new&(lamp>0.)
 assert not (prior&new).any() and not d['obs'][new].any()
 return d,new,history
def measured(src,root):
 root=Path(root)
 if not all((root/f).exists()for f in ('replacement.npy','extended_test.npy')):evidence(src,root)
 prior=np.load(root/'Calibrated/fusion.npz')
 d=dict(prior);d,extra,notes=adopt(d,root)
 from identity8 import evaluate
 flags,events=evaluate(d,dict(np.load(root/'observations.npz')))
 info=dict(additional=int(extra.sum()),withheld=int(flags.sum()),evidence=notes)
 (root/'extended-info.json').write_text(json.dumps(info,indent=1))
 np.savez_compressed(root/'extended-audit.npz',valid=d['valid'],obs=d['obs'],added=extra,withheld=flags)
 print('CONTINUITY',root,'restored',extra.sum(),len(notes),'sessions, suppressed',int(flags.sum()),flush=True)
if __name__=='__main__':measured(*sys.argv[1:])