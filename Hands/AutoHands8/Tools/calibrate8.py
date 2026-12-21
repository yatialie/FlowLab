"""The display rig and the measured hand have independent definitions of the wrist.
Maintain the original measurements separately and apply occlusion rules to both representations."""
from stages import R
from pathlib import Path
import numpy as np,sys,json,shutil
from bind8 import armature
from bridge8 import restore
def calibrate(d,raw,ev,model,strength=.92,passes=None):
 c=armature(d,raw,model,strength,ev,passes)
 alt={k:v.copy() for k,v in d.items()}
 alt['xyz']=c['actor_xyz'].copy()
 alt,refit=restore(alt,ev);d,record=restore(d,ev)
 diff=alt['valid']^d['valid']
 actor=np.where(diff[:,:,None,None],d['xyz'],alt['xyz'])
 actor[~d['valid']]=np.nan
 d.update(actor_xyz=actor,actor_scale=c['actor_scale'],model_trust=c['model_trust'],reverse_weight=c.get('reverse_weight',np.zeros_like(d['score'])))
 return d,record
def make(folder,target='Bind',file='observations.npz',model='bind3000',strength=.92):
 folder=Path(folder);dest=folder/target;dest.mkdir(exist_ok=True,parents=True)
 d=dict(np.load(folder/file));raw=dict(np.load(folder/('expanded.npz' if file in ('carried.npz','joined.npz') else 'raw.npz')));ev=dict(np.load(folder/'appearance.npz'))
 if file=='carried.npz'and (folder/'boundary.npy').exists():ev['boundary']=np.load(folder/'boundary.npy')
 model=dict(np.load(R/'Models'/(model+'.npz')))
 out,record=calibrate(d,raw,ev,model,float(strength),dict(np.load(folder/"evidence.npz")))
 assert np.isfinite(out['xyz'][out['valid']]).all() and np.isfinite(out['actor_xyz'][out['valid']]).all()
 np.savez(dest/'fusion.npz',**out);shutil.copy2(folder/'optics.json',dest/'optics.json')
 (dest/'bridged.json').write_text(json.dumps(record))
 print('CALIBRATED',len(record),out['actor_scale'],out['valid'].sum(0),out['model_trust'][out['obs']].mean(),flush=True)
 return dest
if __name__=='__main__':make(*sys.argv[1:])