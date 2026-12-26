"""Verify the measured transitions of the four S4 transfers and the three live interactions."""
from pathlib import Path
import csv,hashlib,json
import numpy as np
root=Path(__file__).resolve().parents[5]/'Results/Object01'
source=root/'Grip/S4'
base=root/'UE'
def table(file):return list(csv.DictReader(file.open(encoding='utf-8-sig')))
def vec(rows,keys):return np.array([[float(row[k]) for k in keys.split()] for row in rows])
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest().lower()
ownership=table(source/'ownership.csv')
owner=vec(ownership,'attached')[:,0].astype(bool)
clk={r['event']:int(r['frame']) for r in table(source/'motion_events.csv')}
indices=np.flatnonzero(owner)
assert indices[0]<clk['lift'] and indices[-1]+1==clk['land']<clk['release']
measured={}
for i,k in enumerate(('Normal','Small','Offset','Both','Play')):
    d=base/('S4-'+k)
    checks=json.loads((d/'verified.json').read_text('utf8'))
    assert checks['frames']==len(ownership) or k=='Play'
    assert checks['movie']==sha(d/'UE.mp4') and checks['raw']==sha(d/'UE-pose.bin')
    runtime=table(d/'runtime.csv');control=table(d/'control.csv')
    s=vec(control,'source_frame')[:,0].astype(int)
    active=vec(runtime,'attached')[:,0].astype(bool)
    assert np.array_equal(active,owner[s])
    pos=vec(runtime,'cx cy cz')
    mag=vec(runtime,'grip')[:,0]
    lands=np.flatnonzero(s==clk['land'])
    assert np.all(~active[lands]) and np.all(active[lands-1]) and np.all(mag[lands]>.99)
    assert np.all(pos[lands,2]<.001) and np.all(pos[lands-1,2]>.001)
    rising=np.flatnonzero(s==clk['lift'])
    assert np.all(pos[rising-1,2]<.001) and np.all(active[rising-1]) and np.all(pos[rising,2]>.001)
    if k!='Play':
        assert np.all(s==np.arange(len(s)))
        assert np.ptp(pos[:clk['lift']],axis=0).max()<1e-6
        assert np.ptp(pos[clk['land']:],axis=0).max()<1e-6
        assert np.allclose(pos[0],([3.5,5,0] if i>=2 else [0,0,0]))
        assert int(control[0]['take'])==i
    measured[k]=dict(frames=len(s),attached=int(active.sum()),land=lands.tolist(),lift=rising.tolist(),peak_z_cm=round(float(pos[:,2].max()),5),masks_match=True)
print(measured)
(base/'S4-Play/ownership-check.json').write_text(json.dumps(measured,indent=2),'utf8')

