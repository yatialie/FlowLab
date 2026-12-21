"""Verify the late component against exactly the files the player will open."""
import numpy as np,sys,os,json
from reel8 import setup,T,Q,R,sha,get,copy,LABELS
from ellipse8 import check
from sustain8 import adopt
from identity8 import evaluate
from record import probe
from pathlib import Path
def run():
 check()
 details={}
 for k in ['Arcade','Lab','Repeated','Screen','Campaign']:
  isextra=k in ['Repeated','Screen']
  root=R/('Runs'if isextra else 'Full')/k;work=root/'Calibrated'
  first=dict(np.load(work/'fusion.npz'))
  d,add,episodes=adopt(first,root)
  assert not add.any()
  mask,events=evaluate(d,dict(np.load(root/'observations.npz')))
  if k=='Screen':mask[:]=False
  data=np.load((root/'Screened' if k=='Campaign'else work)/'fusion.npz')
  assert np.array_equal(d['valid']&~mask,data['valid'])
  target=T/k if not isextra else (Q/'Occlusion'if k=='Repeated'else None)
  if target:
   output=np.load(target/'Hands.npz');accepted=output['valid']
   assert np.array_equal(accepted,data['valid'])
   for col in ('xyz','uv','obs','source'):
    assert np.array_equal(output[col][accepted],d[col][accepted],equal_nan=True)
  info=dict(stable=True,extra=int(add.sum()),duplicates=int(mask.sum()),frames=int(len(data['valid'])),measured=int(data['obs'].sum()),estimated=int((data['valid']&~data['obs']).sum()),mask=sha(root/'extended-audit.npz'))
  details[k]=info;print(k,info,flush=True)
 (R/'Check/coverage_check.json').write_text(json.dumps(details,indent=2))
if __name__=='__main__':run()
