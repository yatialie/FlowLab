"""Independent checks of the recorded three-cycle interaction plus a numeric reuse stress test."""
import json,csv,sys
from pathlib import Path
import numpy as np
folder=Path(__file__).resolve().parents[5]/'Results/Object01/UE'
d=folder/(sys.argv[1] if len(sys.argv)>1 else 'S3-Play3')
load=lambda p: list(csv.DictReader(p.open(encoding='utf-8-sig')))
dock=load(d/'dock.csv');control=load(d/'control.csv');run=load(d/'runtime.csv')
files=json.loads((d/'input.json').read_text('utf-8-sig'))
ix={Path(f['Path']).name:Path(f['Path']) for f in files}
marks={i['event']:int(i['frame']) for i in load(ix['motion_events.csv'])}
motion=load(ix['Motion.csv'])
assert len(dock)==len(run)==len(control)
array=lambda rows,fields:np.array([[float(v[k]) for k in fields.split()] for v in rows])
cup=array(run,'cx cy cz')
raw=array(motion,'dx dy dz')
ctrl=array(control,'source_frame take phase active')
delta=array(dock,'dx_mm dy_mm')
target=array(dock,'target_x_cm target_y_cm')
src=ctrl[:,0].astype(int)
weight=array(dock,'weight').ravel()
l=marks['land'];a=marks['apex'];r=marks['release']
assert r>l>a
assert np.all(weight[src<=a]==0) and np.all(weight[src>=l]==1)
assert np.all(delta[src<=a]==0)
n=np.linalg.norm
corrstep=n(np.diff(delta,axis=0),axis=1)
active=ctrl[:,3].astype(bool)
landed=src>=l
starts=np.flatnonzero(np.diff(np.r_[0,landed.astype(int)])==1)
assert len(starts)==3
assert np.max(n(cup[landed,:2]-target[landed],axis=1))<1e-5
assert np.max(abs(cup[landed,2]))<1e-5
if 'ownership.csv' in ix:
    owner=load(ix['ownership.csv'])
    expected_ownership=array(owner,'attached').ravel().astype(bool)
    assert np.array_equal(active,expected_ownership[src.astype(int)])
    assert active[src==l-1].all()
    assert not active[src>=l].any()
    assert np.all(array(run,'grip')[landed&(src<r)]>=.99)
else:assert np.all(active[(src>=l)&(src<r)])
assert np.max(abs(cup[:,2]-raw[src,2]))<.00001
assert np.max(abs((cup[:,:2]-target-raw[src,:2])*10-delta))<.0001
assert np.max(corrstep[1:][np.diff(src,axis=0)[1:]>=0])<.5
assert np.max(n(delta,axis=1))<=10.
# This is repeated arithmetic on the frozen clip, not additional runs of Unreal.
def reuse(data,nrounds):
    loc=np.zeros(2)
    for _ in range(nrounds):
        landing=loc+data[l,:2]
        eligible=n(landing)<=1 and abs(data[l,2])<=.2 and np.max(n(data[l:]-data[l],axis=1))<=.1
        loc=(np.zeros(2) if eligible else loc+data[-1,:2])
    return float(n(loc)*10)
alternative=raw.copy();alternative[l:,0]+=2.
report={'ue_cycles':3,'landed_at':starts.tolist(),'grip_release_delay_frames':r-l,
 'raw_offset_mm':n(raw[l,:2])*10,'maximum_xy_correction_mm':float(n(delta,axis=1).max()),
 'peak_additional_motion_mm_per_step':float(corrstep[np.diff(src)>=0].max()),
 'measured_landing_xy_error_mm':[float(n(cup[t,:2]-target[t])*10) for t in starts],
 'numeric_only_repeat_1000_final_mm':reuse(raw,1000),'numeric_only_shifted_by_2cm_once_mm':reuse(alternative,1)}
assert report['numeric_only_repeat_1000_final_mm']==0 and report['numeric_only_shifted_by_2cm_once_mm']>10
(d/'home.json').write_text(json.dumps(report,indent=2),'utf8')
print(report)
