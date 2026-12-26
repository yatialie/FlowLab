"""Post-fit assessment only. Vision and hand solvers do not import this file."""
from dual import *
import csv
tests={'Room':('Room','B','Rifle'),'Front':('Room','Front','Rifle'),'Side':('Room','Side','Rifle'),'Bare':('Bare','B','Rifle'),'Dim':('Pilot-Room','B','Rifle'),'Other':('Other','B','Pistol'),'Fast':('Fast','B','Turn')}
def sources(k):
 a,b,clip=tests[k]
 return [B/(a+'-'+x)for x in ('A',b)]
def truth(k):
 a,b=sources(k)
 for directory in (a,b):
  r=load(directory/'verified.json')
  assert sha(directory/'poses.bin')==r['poses'] and sha(directory/'views.bin')==r['views']
 assert sha(a/'poses.bin')==sha(b/'poses.bin')
 A,pa=readcam(a/'views.bin');B0,pb=readcam(b/'views.bin')
 assert np.max(abs(pb-pb[0]))<1e-6 and np.max(abs(B0-B0[0]))<1e-6
 T=np.repeat(np.eye(4)[None],len(A),0)
 T[:,:3,:3]=B0.transpose(0,2,1)@A
 T[:,:3,3]=np.einsum('nji,nj->ni',B0,pa-pb)
 return T
def norm(x):return np.linalg.norm(x,axis=-1)
def angle(R,Q):return np.degrees(Rot.from_matrix(R@Q.transpose(0,2,1)).magnitude())
def unit(x):return x/norm(x)[:,None]
def metric(h,gt,s):
 h=h.copy();h[:,:3,3]*=s
 dt=h[:,:3,3]-gt[:,:3,3]
 pts=np.array([[0,0,50],[-10,0,50],[10,0,50],[0,10,50],[0,-10,50]])
 diff=pts@(h[:,:3,:3]-gt[:,:3,:3]).transpose(0,2,1)+dt[:,None,:]
 return norm(dt)*10,10*np.sqrt(np.mean(norm(diff)**2,axis=1))
def stats(x):
 y=x[np.isfinite(x)]
 if not len(y):return None
 return dict(n=len(y),median=float(np.median(y)),p90=float(np.percentile(y,90)),peak=float(np.max(y)))
def spans(mask):
 return [[int(a),int(b-1)]for a,b in np.flatnonzero(np.diff(np.r_[0,mask.astype(int),0])).reshape(-1,2)]
def inspect(k,extent=False):
 folder=J/k
 f=folder/'blind.npz';spec=load(folder/'blind.json');assert spec['output']==sha(f)and spec['code']==sha(S/'reconstruct.py')
 obs=np.load(f);h=obs['h'];gt=truth(k);valid=np.isfinite(h[:,0,0]);assert len(gt)==len(h)
 a,b=sources(k)
 fo=[load(p/'verified.json')['cfg']['fov']for p in (a,b)]
 raw=np.load(folder/'tracks.npz')
 score=dict(frames=len(gt),valid=int(valid.sum()),missing=spans(~valid),fovUE=fo,status=spec['status'],rawMatchMedian=float(np.median(raw['keys'][:,1])),fundamentalInliersMedian=float(np.median(raw['keys'][:,2])))
 if not valid.any():return score,[]
 v=h[valid];t=gt[valid]
 r=angle(v[:,:3,:3],t[:,:3,:3])
 d=np.rad2deg(np.arccos(np.sum(unit(v[:,:3,3])*unit(t[:,:3,3]),axis=1).clip(-1,1)))
 relative=norm(v[:,:3,3]/np.median(norm(v[:,:3,3]))-t[:,:3,3]/np.median(norm(t[:,:3,3])))*100
 # Extra distance control: grant only the first usable camera separation, never align orientation, time or offsets.
 s=norm(t[0,:3,3])/norm(v[0,:3,3]);p0,e0=metric(v,t,s)
 score.update(fov=np.degrees(2*np.arctan(960/obs['focal'])).tolist(),rotation=stats(r),direction=stats(d),normalizedPercent=stats(relative),inliers=stats(obs['quality'][valid,0]),residual=stats(obs['quality'][valid,1]),firstLengthScale=float(s),oraclePosition=stats(p0),oracleProbe=stats(e0),actualBaseline=stats(norm(t[:,:3,3])),motionAngleMax=float(angle(gt[:,:3,:3],gt[0:1,:3,:3]).max()))
 # Image reprojection invariance. Rescale all reconstructed landmarks and translations in the same coordinate frame.
 xyz=obs['xyz']
 def test_scale(factor):
  z=(xyz*factor-v[0,:3,3]*factor)@v[0,:3,:3]
  return z[:,:2]/z[:,2:]*obs['focal'][0]
 score['scalePx']=max(float(abs(test_scale(m)-test_scale(1)).max())for m in [.5,1.8,2.])
 p=e=np.full(len(v),np.nan)
 if extent and (folder/'scale.json').exists():
  z=load(folder/'scale.json')
  if z['accepted']:
   p,e=metric(v,t,z['s'])
   score.update(scalePrior=z['s'],baselineBiasPercent=float((z['s']/np.median(norm(t[:,:3,3]))-1)*100),automaticPosition=stats(p),automaticProbe=stats(e),below10=int((e<10).sum()),frozenProbe=stats(metric(np.repeat(v[:1],len(v),0),t,z['s'])[1]))
 rows=np.full((len(gt),7),np.nan);rows[valid]=np.stack([r,d,relative,p0,e0,p,e],axis=1)
 return score,[[k,i,int(valid[i]),*[round(float(y),6)if np.isfinite(y)else '' for y in row]]for i,row in enumerate(rows)]
if __name__=='__main__':
 res={};rows=[];extent='--final' in sys.argv
 for k in tests:
  if not (J/k/'blind.json').exists():continue
  x,table=inspect(k,extent)
  if not len(table):table=[[k,j,0]+['']*7 for j in range(x['frames'])]
  res[k]=x;rows.extend(table)
  print(k,x['valid'],x['frames'],x['status'], 'fov',np.round(x.get('fov',[]),3),'errors',[(name,round(x[name]['median'],3),round(x[name]['p90'],3))for name in ['rotation','direction','normalizedPercent','oracleProbe','automaticProbe']if name in x])
 if extent:
  assert len(res)==len(tests)
  save(E/'spatial.json',res)
  with (E/'camera.csv').open('w',encoding='utf-8-sig',newline='')as f:
   w=csv.writer(f);w.writerow('pair,frame,valid,rotationDeg,directionDeg,normalizedPercent,knownPositionMm,knownProbeMm,autoPositionMm,autoProbeMm'.split(','));w.writerows(rows)

