"""Self-calibrate the support needed to keep a motion track in domain-shifted footage.
No labels are read here. The original confidence, source image positions, and frame timing
are never replaced in the published data. Weak but tracked poses are explicitly flagged.
"""
from pathlib import Path
import sys,shutil,json,numpy as np
from scipy.ndimage import gaussian_filter1d
from fusion import intervals,norm
from stages import R
from reconstruct import refine
from continuity import run
from presence import main as screen
def domain_score(x):
 # Learn the usual detection score from the actual stream, relative to the
 # quantiles of detected hands in the independent training set. No per-title setting.
 train=np.load(R/'Models/trust.npz')['quantiles']
 good=x['obs']&np.isfinite(x['score'])
 raw=x['score'];fps=float(x['fps']);use=raw[good]
 if len(use)<int(max(10,fps*.35)):return np.array(raw),dict(applied=False,samples=len(use))
 q=np.percentile(use,[10,50,90])
 offset=np.clip((train[1]-q[1])/(train[1]-train[0]),0.,1.)
 # Keep the original ordering of measurements and make no change to the upper tail.
 paired=(x['source']==3).astype(float)
 key=x['uv']
 handsize=np.nan_to_num(norm(key.max(2)-key.min(2)))/float(x['size'][0])
 near=gaussian_filter1d(good.astype(float),max(1.,fps*.062),axis=0)
 agreement=(.54+.46*paired)*np.clip(near/.57,0.,1.)*np.clip((handsize-.026)/.048,0.,1.)
 gain=np.clip((train[2]-q[1])/(1.-q[1]+1.e-6),0,.78)
 score=raw+offset*gain*agreement*(1.-raw)*np.clip(raw/np.maximum(.14,q[0]),0.,1.)
 return np.where(good,score,raw),dict(applied=bool(offset>.001),samples=len(use),shift=float(offset),maxGain=float(gain),clipQuantiles=q.tolist())
def prepare(video,base):
 base=Path(base)
 raw=dict(np.load(base/'fusion.npz'));score,info=domain_score(raw)
 (base/'domain.json').write_text(json.dumps(info,indent=2))
 print('Confidence shift',info,flush=True)
 if not info['applied']:return base
 new=base/'Adaptive';new.mkdir(exist_ok=True)
 np.savez(new/'fusion.npz',**dict(raw,score=score))
 for filename in ['evidence.npz','flow.npz','optics.json']:
  if (base/filename).exists():shutil.copy2(base/filename,new/filename)
 refine(new);run(video,new)
 return new
def produce(video,base):
 base=Path(base);p=prepare(video,base);d=screen(p)
 if p!=base:
  raw=dict(np.load(base/'fusion.npz'))
  weak=d['obs']&(raw['score']<np.load(R/'Models/trust.npz')['quantiles'][1])
  d['score']=np.where(d['obs'],raw['score'],0)
  d['risk'][weak]=np.maximum(d['risk'][weak],.76)
  d['domain_weak']=weak
  store=base/'Playback';store.mkdir(exist_ok=True)
  np.savez(store/'fusion.npz',**d)
  for f in ['optics.json','presence.json']:shutil.copy2(p/'Playback'/f,store/f)
 return d
if __name__=='__main__':produce(*sys.argv[1:])
