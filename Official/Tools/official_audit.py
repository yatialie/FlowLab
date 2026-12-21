import sys,json,numpy as np
from pathlib import Path
for name in sys.argv[1:]:
 d=Path("C:/FlowLab/Official/Results")/name
 u=json.loads((d/'ue.json').read_text());b=np.load(d/'tracked.npz')
 x=b['xyz'][:,[list(b['bones']).index(i) for i in u['bones']]]*[100,-100,100];y=np.array(u['xyz'])
 assert x.shape==y.shape and np.isfinite(y).all()
 dist=np.linalg.norm(x-y,axis=-1)*10
 report={'frames':len(y),'bones':len(u['bones']),'samples':int(dist.size),'max_mm':float(dist.max()),'mean_mm':float(dist.mean()),'pelvis_min_cm':y[:,0].min(0).tolist(),'pelvis_max_cm':y[:,0].max(0).tolist()}
 from scipy.spatial.transform import Rotation
 def relative(q):
  r=Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(len(x),-1,3,3)
  return r@np.swapaxes(r[0],-2,-1)
 ix=[list(b['bones']).index(i) for i in u['bones']]
 refl=np.diag([1.,-1.,1.])
 rb=refl@relative(b['axes'][:,ix][:,:,[1,2,3,0]])@refl
 ru=relative(np.asarray(u['axes']))
 error=np.rad2deg(Rotation.from_matrix((np.swapaxes(ru,-1,-2)@rb).reshape(-1,3,3)).magnitude()).reshape(len(x),-1)
 report.update(finger_samples=int(error[:,20:].size),max_finger_mm=float(dist[:,20:].max()),max_finger_angle_deg=float(error[:,20:].max()),mean_finger_angle_deg=float(error[:,20:].mean()),max_angle_deg=float(error.max()),max_ankle_span_mm=float(np.max(np.ptp(y[:,16:18,:2],axis=0))*10))
 print(name,report)
 (d/'transfer.json').write_text(json.dumps(report,indent=2))
 assert dist.max()<2.5
