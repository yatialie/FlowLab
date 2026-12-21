import sys,json,numpy as np
from pathlib import Path
for name in sys.argv[1:]:
 d=Path("C:/FlowLab/Results")/name
 u=json.loads((d/'ue.json').read_text());b=np.load(d/'tracked.npz')
 x=b['xyz'][:,[list(b['bones']).index(i) for i in u['bones']]]*[100,-100,100];y=np.array(u['xyz'])
 assert x.shape==y.shape and np.isfinite(y).all()
 dist=np.linalg.norm(x-y,axis=-1)*10
 report={'frames':len(y),'bones':len(u['bones']),'samples':int(dist.size),'max_mm':float(dist.max()),'mean_mm':float(dist.mean()),'pelvis_min_cm':y[:,0].min(0).tolist(),'pelvis_max_cm':y[:,0].max(0).tolist()}
 print(name,report)
 (d/'transfer.json').write_text(json.dumps(report,indent=2))
 assert dist.max()<2.5

