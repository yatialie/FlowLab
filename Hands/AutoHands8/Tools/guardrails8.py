"""Small deterministic regressions of generic occlusion, edge, and coordinate rules."""
from stages import R
from bridge8 import fill,restore
from splice8 import translate
from fusion import project,norm,unit
from skeleton import bones
from badges import states
from freeze8 import verify
import numpy as np,json
from scipy.spatial.transform import Rotation as Rot
from surface import input0
def synthetic(n=132):
 seed=np.concatenate([np.zeros((1,3)),np.concatenate((input0['J'],(input0['J'][:,-1]+input0['E'][:,-1])[:,None]),axis=1).reshape(20,3)],0)
 seed=seed[np.argsort(np.r_[0,5:21,1:5])]/100.
 ref=np.stack([seed*[-1.,-1.,1.],seed*[1.,-1.,1.]])
 kps=np.repeat(ref[None],n,0)+np.array([[-.12,.11,.45],[.12,.11,.45]])[None,:,None]
 shape=(n,2);b=np.ones(shape,bool);f=b*1.;w=960.;size=np.array([1920,1080])
 d=dict(valid=b.copy(),obs=b.copy(),xyz=kps,uv=project(kps,w,size),focal=w,size=size,score=f*.95,risk=f*0.,fingers=np.ones((n,2,6)),touch=f,source=b.astype('i'),cuts=np.zeros(n,bool),abrupt=~b,interpolated=~b,suppressed=~b,confidence=np.full((n,2,21),.71),fps=30.,rescue=~b)
 return d
def trial(a,b,escape=False,visible=False,cross=False,jump=False):
 d=synthetic();before=d['xyz'].copy();ev={k:np.zeros(d['valid'].shape)for k in ['novelty','palm','pulse','boundary']}
 if escape:
  d['xyz'][:,0,:,1]+=.17
  d['uv']=project(d['xyz'],d['focal'],d['size'])
 if visible:ev['boundary'][a:b,0]=.87
 if jump:
  d['xyz'][b:,0,:,0]+=.42;d['uv']=project(d['xyz'],d['focal'],d['size'])
 if cross:d['cuts'][(a+b)//2]=True
 for key in ('obs','valid'):d[key][a:b,0]=False
 for key in ('xyz','uv'):d[key][a:b,0]=np.nan
 d['confidence'][a:b,0]=0.
 out,_=restore(d,ev)
 active=out['valid'][a:b,0]
 assert not out['obs'][a:b,0].any()
 assert np.allclose(out['xyz'][:,1],before[:,1])
 if active.any():
  assert active.all() and out['borrowed'][a:b,0].all()
  assert np.isnan(out['touch'][a:b,0]).all() and np.isnan(out['fingers'][a:b,0]).all()
  vals=norm(bones(out['xyz'][:,0]))
  assert np.max(abs(vals-vals[0]))<1.e-6
 return bool(active.any())
def check():
 cfg=verify()
 proof={}
 def confirm(k,result):
  if not bool(result):raise AssertionError(k)
  proof[k]=True
 confirm('supported interior dropout',trial(57,65))
 confirm('never bridge a shot transition',not trial(57,65,visible=True,cross=True))
 confirm('do not create a hand before the first observation',not trial(0,22,visible=True))
 confirm('do not hold a hand after the last observation',not trial(96,132,visible=True))
 confirm('large change in position rejected',not trial(50,56,jump=True))
 confirm('unbounded occlusion rejected',not trial(22,87,visible=True))
 confirm('cropped wrist alone is insufficient',not trial(56,72,escape=True))
 confirm('stable torso-relative palm can be inferred with visual support',trial(56,72,escape=True,visible=True))
 x=synthetic();before={k:v.copy()if hasattr(v,'copy')else v for k,v in x.items()}
 before['valid'][48:54,0]=False;before['obs'][48:54,0]=False
 x['xyz'][48:54,0,:,2]+=.165
 good,_,changes=translate(x,synthetic(),before,{})
 q=norm(np.diff(good['xyz'][:,0,0],axis=0))
 confirm('reacquisition removes an abrupt new depth displacement',q.max()<.10 and good['valid'].all())
 confirm('measured surrounding samples unchanged',np.array_equal(before['xyz'][before['valid']],good['xyz'][before['valid']]))
 d=synthetic();d['weak']=~d['obs'];d['secondary']=~d['obs'];d['withheld']=~d['obs'];d['optical']=~d['obs'];d['occlusion']=~d['obs']
 d['occlusion'][3,0]=True;d['obs'][3,0]=False;d['optical'][4,1]=True;d['obs'][4,1]=False
 confirm('review distinguishes optical tracking and occlusion',states(d)[3,0]==8 and states(d)[4,1]==5)
 record=dict(checks=proof,total=len(proof),modelFiles=len(cfg['files']))
 (R/'Check/guardrails.json').write_text(json.dumps(record,indent=2))
 print('PASS',record['total'])
if __name__=='__main__':check()