"""STRICTLY post-hoc benchmark. Never imported by inference or export.
MPJPE/pixel errors are vs ARKit and retain different joint definitions.
A missing side counts as a miss for threshold metrics, never a zero-error observation.
"""
from pathlib import Path
import numpy as np,sys,json,csv
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Bench/packages'))
import h5py
norm=lambda a:np.linalg.norm(a,axis=-1)
tips=np.array([4,8,12,16,20])
def target(file):
 keys=['Hand']+[f+j for f in ['Thumb','IndexFinger','MiddleFinger','RingFinger','LittleFinger'] for j in ['Knuckle','IntermediateBase','IntermediateTip','Tip']]
 with h5py.File(file,'r') as h:
  K=h['camera/intrinsic'][:];a=h['transforms'];cam=np.linalg.inv(a['camera'][:])
  if 'confidences' not in h:raise ValueError('This protocol needs joint confidences')
  def side(name):
   pts=np.stack([a[name+k][:,:3,3] for k in keys],axis=1)
   conf=np.stack([h['confidences'][name+k][:].ravel() for k in keys],axis=1)
   return pts@cam[:,:3,:3].transpose(0,2,1)+cam[:,None,:3,3],conf
  (l,a1),(r,b1)=side('left'),side('right')
 P=np.stack((l,r),1);C=np.stack((a1,b1),1)
 raw=P@K.T;uv=raw[...,:2]/raw[...,2:].clip(1.e-6)
 return P,uv,C,K
def raw(d):
 n=int(d['n']);shape=(n,2)
 T=np.full((*shape,21,3),np.nan);U=T[...,:2].copy()
 seen=np.zeros(shape,bool);obs=seen.copy();S=np.zeros(shape)
 for i in np.argsort(d['score']):
  f,h=int(d['frame'][i]),int(d['side'][i])
  T[f,h]=d['xyz'][i];U[f,h]=d['uv'][i]
  seen[f,h]=True;obs[f,h]=d['measured'][i]>0;S[f,h]=d['score'][i]
 return T,U,obs,seen,S
def read(data):
 d=dict(np.load(data))
 if 'frame' in d:return (*raw(d),d)
 return d['xyz'],d['uv'],d['obs'],d['valid'],d['score'],d
def stats(seq):
 a=seq[np.isfinite(seq)]
 if not len(a):return {'n':0,'mean':None,'median':None,'p95':None}
 return dict(n=int(a.size),mean=float(np.mean(a)),median=float(np.median(a)),p95=float(np.percentile(a,95)))
def runs(a):
 edges=np.diff(np.r_[0,np.int32(a),0])
 return list(zip(np.where(edges==1)[0],np.where(edges==-1)[0]))
def score(dpath,ref,write=True):
 dpath=Path(dpath)
 T,U,obs,has,S,d=read(dpath)
 T=T.copy();U=U.copy()
 P,uv,C,K=target(ref)
 assert T.shape==P.shape,(T.shape,P.shape)
 W,H=d['size'];fps=float(d['fps'])
 eligible=(C>=.5)&(P[...,2]>.05)&(uv[...,0]>=0)&(uv[...,1]>=0)&(uv[...,0]<W)&(uv[...,1]<H)&np.isfinite(P).all(-1)
 wh=eligible[:,:,0]&(eligible.sum(-1)>=8)
 elig=eligible&wh[...,None]
 ok=has&wh
 T[~has]=np.nan;U[~has]=np.nan
 assert np.isfinite(T[has]).all()
 xyzErr=norm(T-P)*1000.
 delta=(T-T[:,:,:1])-(P-P[:,:,:1])
 rel=norm(delta)*1000.
 pix=norm(U-uv)
 dtip=rel[:,:,tips];vt=elig[:,:,tips]
 # A possible side swap must be both closer to the opposite wrist and separated by 5% width.
 cross=norm(U[:,:,0]-uv[:,::-1,0])
 near=ok&(pix[:,:,0]<.05*W)
 swap=ok&wh[:,::-1]&(cross+.05*W<pix[:,:,0])&(cross<.06*W)
 matched=elig&has[...,None]
 center=(T[:,:,tips]-T[:,:,3:4])
 gapref=norm(P[:,:,4]-P[:,:,8]);gaphat=norm(T[:,:,4]-T[:,:,8]);gapok=(matched[:,:,4]&matched[:,:,8])
 # Same-frame two-hand relationships in metric coordinates.
 spread=norm(T[:,0,0]-T[:,1,0]);spreadref=norm(P[:,0,0]-P[:,1,0])
 def diff(a,ax=0):return np.diff(a,axis=ax)
 vel=norm(diff(delta[:,:,tips]))*1000
 acc=norm(diff(diff(delta[:,:,tips])))*1000
 joint=np.arange(1,21)
 report=dict(name=dpath.stem,frames=len(P),fps=fps,width=int(W),height=int(H),fov=float(np.rad2deg(2*np.arctan2(.5*W,float(d['focal'])))),
  referenceFov=float(np.rad2deg(2*np.arctan2(.5*W,K[0,0]))),eligibleHands=int(wh.sum()),outsideOrLow=int((~wh).sum()),allHandFrames=int(wh.size),
  observed=int((wh&obs).sum()),available=int(ok.sum()),possibleSwaps=int(swap.sum()),wristWithin5pct=int(near.sum()),
  observedTotal=int(obs.sum()),availableTotal=int(has.sum()),noOutput=int((~has).sum()),
  gapEstimate=int((has&~obs).sum()),wristPx=stats(pix[:,:,0][ok]),wristMm=stats(xyzErr[:,:,0][ok]),
  bonesMm=stats(rel[:,:,1:][elig[:,:,1:]]),tipPx=stats(pix[:,:,tips][vt]),tipLocalMm=stats(dtip[vt]),
  tipAbsMm=stats(xyzErr[:,:,tips][vt]),eligibleTips=int(vt.sum()),tip20=int(((dtip<20)&vt).sum()),tip30=int(((dtip<30)&vt).sum()),
  tip50=int(((dtip<50)&vt).sum()),tipVelErrMmFrame=stats(vel[vt[:-1]&vt[1:]]),
  tipAccelErrMmFrame2=stats(acc[vt[2:]&vt[1:-1]&vt[:-2]]),
  tipByFinger=[stats(dtip[:,:,j][vt[:,:,j]]) for j in range(5)],
  pinchWidthErrorMm=stats(abs(gapref-gaphat)[gapok]*1000),spanErrorMm=stats(abs(spread-spreadref)[ok.all(-1)]*1000),
  excludedFingertipLowOrOutside=int(vt.size-vt.sum()))
 print(dpath.parent.name,dpath.stem,'hands obs/eligible',report['observed'],int(wh.sum()),'near',int(near.sum()),'swaps',swap.sum(),'tip20',round(100*report['tip20']/max(vt.sum(),1),2),'med/p95')
 print('  '+'  '.join(f'{k} {report[k]["median"]:.2f}/{report[k]["p95"]:.2f}' for k in ('wristMm','wristPx','bonesMm','tipPx','tipLocalMm','tipVelErrMmFrame','tipAccelErrMmFrame2','pinchWidthErrorMm','spanErrorMm') if report[k]['n']))
 if write:
  root=dpath.parent/'eval';root.mkdir(exist_ok=True)
  (root/(dpath.stem+'.json')).write_text(json.dumps(report,indent=1))
  np.savez_compressed(root/(dpath.stem+'.npz'),wh=wh,vt=vt,tip=dtip,absTip=xyzErr[:,:,tips],wrist=xyzErr[:,:,0],wristPx=pix[:,:,0],px=pix[:,:,tips],swap=swap,near=near,obs=obs,valid=has,vel=vel,acc=acc)
 return report
if __name__=='__main__':
 name=sys.argv[1]
 for key in sys.argv[2:]:score(ROOT/'Runs'/name/(key+'.npz'),ROOT/'Bench'/(name+'.hdf5'))