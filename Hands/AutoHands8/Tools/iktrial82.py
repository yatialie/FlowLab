"""Pre-integration regression on all old clips. No selected joints, times or interval overrides."""
from stages import R,step
from palm82 import palm_guard
import numpy as np,json,sys,shutil,time
from pathlib import Path
def test(k):
 base=R/('Full'if k in ('Arcade','Lab','Campaign')else'Runs')/k;prev=base/'Calibrated'
 root=R/'Trials/Turn'/k;root.mkdir(exist_ok=True,parents=True)
 d=dict(np.load(prev/'fusion.npz'))
 sel=np.load(base/'association_decision.npz')['valid']
 assert not (sel&~d['valid']).any()
 d['valid']=sel;d['obs']&=sel
 info=palm_guard(d)
 np.savez(root/'fusion.npz',**d);(root/'wrist.json').write_text(json.dumps(info,indent=1))
 shutil.copyfile(prev/'forearm.npz',root/'forearm.npz')
 print('WRIST',k,info,flush=True)
 step('solve82',root,'motion')
 step('artifacts8',root/'motion.npz')
if __name__=='__main__':
 for p in sys.argv[1:]:test(p)
