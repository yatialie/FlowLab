"""Recheck actual UE frame, input and attachment logs without any scoring skeleton."""
from pathlib import Path
import sys,csv,json,hashlib
import cv2,numpy as np
base=Path(__file__).resolve().parents[5]/'Results/Object01/UE'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def data(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def report(tag):
    folder=base/tag
    ctl=data(folder/'control.csv')
    state=data(folder/'runtime.csv')
    media=np.loadtxt(folder/'frames.csv',delimiter=',')
    n=len(ctl)
    assert all(sha(Path(i['Path']))==i['Hash'].lower() for i in json.loads((folder/'input.json').read_text('utf-8-sig')))
    assert n==len(state)==len(media) and np.array_equal(media[:,0],np.arange(n))
    assert np.max(np.abs(media[:,5:7]))<.0001
    track=(folder/'UE-pose.bin').read_bytes()
    assert len(track)==n*(66*28+4) and np.isfinite(np.frombuffer(track,dtype='<f4')).all()
    view=(folder/'Render.log').read_text('utf8',errors='ignore')
    series=tag[:2]
    assert series in ('S3','S4') and f'{series} DONE frames={n}' in view and ': Error:' not in view
    cap=cv2.VideoCapture(str(folder/'UE.mp4'));cv2.setNumThreads(1)
    assert cap.get(cv2.CAP_PROP_FPS)==30
    drift=[]
    for i in range(n):
        a=cap.read()[1];b=cv2.imread(str(folder/f'{i:06d}.jpg'))
        assert a is not None and b is not None and a.shape==b.shape
        drift.append(cv2.absdiff(a,b).mean())
    assert not cap.read()[0] and max(drift)<6
    cap.release()
    def v(key,seq=ctl):return np.array([r[key] for r in seq],float)
    def xyz(prefix):return np.stack([v(prefix+k,state) for k in 'xyz'],1)
    s=v('source_frame');take=v('take');paused=v('paused').astype(bool)
    hand=xyz('w');cup=xyz('c');rel=xyz('rel')
    att=v('active').astype(bool);mode=np.array([r['mode'] for r in ctl]);event=np.array([r['key'] for r in ctl])
    result=dict(tag=tag,frames=n,raw=sha(folder/'UE-pose.bin'),movie=sha(folder/'UE.mp4'),peak_rgb_mae=float(max(drift)),key_cmds=int((event!='-').sum()),
        change_ids=np.flatnonzero(np.diff(att)).__add__(1).tolist(),max_cup_target_error_mm=float(v('cup_target_error_mm').max()),
        max_cup_rotation_delta_deg=float(v('angle_error_deg').max()),height_z_cm=[float(cup[:,2].min()),float(cup[:,2].max())])
    if (mode=='REPLAY').all():
        assert np.array_equal(s,np.arange(n))
        assert np.ptp(take)==0 and np.ptp(v('view'))==0
        result.update(variant=int(take[0]),input_frames_identical=True)
    else:
        assert series+' KEY' in view
        def starts(test):return np.flatnonzero(np.diff(np.r_[False,test].astype(int))==1)
        pick=starts(mode=='LIFT');hold=starts(mode=='HOLD');release=starts(mode=='PUT DOWN');rest=starts(mode=='REST')
        assert len(pick)==len(hold)==len(release)==len(rest)==3
        assert np.all(pick<hold) and np.all(hold<release) and np.all(release<rest)
        assert (take[pick]==[0,0,3]).all()
        assert not np.isin(event[:rest[1]],['R','One','Two','T']).any()
        assert (event[paused]=='E_ignored').any()
        assert (paused&(mode=='LIFT')).any() and (paused&(mode=='HOLD')).any()
        assert 'Two_ignored' in event and 'T_ignored' in event and 'R' in event
        assert (event[mode=='LIFT']=='E_ignored').any() and (event[mode=='PUT DOWN']=='E_ignored').any()
        assert len(set(v('view')[mode=='HOLD']))==3
        for i in np.flatnonzero(paused):
            assert np.array_equal(cup[i],cup[i-1]) and np.array_equal(hand[i],hand[i-1])
        intervals=[]
        for i,j,k,h in zip(pick,hold,release,rest):
            assert np.array_equal(np.unique(s[i:h+1]),np.arange(int(s[h])+1))
            assert np.ptp(cup[j:k],axis=0).max()<.0001 and np.ptp(hand[j:k],axis=0).max()<.0001
            mask=att[i:h]
            assert mask.any()
            intervals.append(dict(start=int(i),hold=int(j),put=int(k),done=int(h),seconds=float((k-j)/30),
                hold_cup_range_mm=float(np.linalg.norm(np.ptp(cup[j:k],axis=0))*10),
                attachment_range_mm=float(np.linalg.norm(np.ptp(rel[i:h][mask],axis=0))*10)))
        assert intervals[0]['seconds']>s.max()/30
        assert np.linalg.norm(cup[pick[1]]-cup[pick[1]-1])<.0001
        result.update(interactions=intervals,pause_frames=int(paused.sum()),second_reach_delta_mm=float(np.linalg.norm(cup[pick[1]]-cup[pick[1]-1])*10),
            second_wrist_delta_mm=float(np.linalg.norm(hand[pick[1]]-hand[pick[1]-1])*10))
    (folder/'verified.json').write_text(json.dumps(result,indent=2),'utf8')
    print(result,flush=True)
for label in sys.argv[1:]:report(label)

