"""Offline hand-object hypotheses. No image overlap alone becomes a lift or set-down."""
from dataclasses import dataclass
import argparse
import csv
import json
from pathlib import Path
import time
import numpy as np
from audit import export_folder, segment
from extract import checksum


@dataclass
class Signals:
    t: np.ndarray
    evidence: np.ndarray       # Valid hand and visible object
    near: np.ndarray
    touch: np.ndarray          # Possible surface contact
    wrap: np.ndarray           # Multi-finger evidence
    moving: np.ndarray         # Co-motion after camera compensation
    clear: np.ndarray          # Support-plane clearance above noise
    supported: np.ndarray      # Observed on support


def persistent(mask,t,seconds,minimum=2):
    result=np.zeros(len(t),bool)
    for a,b in segment(mask):
        if b-a+1>=minimum and t[b]-t[a]>=seconds-1e-6:
            result[a:b+1]=True
    return result


def classify(s):
    """Offline, bounded short gaps. Initial holds have an unknown onset."""
    n=len(s.t)
    if n<2 or not np.isfinite(s.t).all() or np.any(np.diff(s.t)<=0):
        raise ValueError('Invalid physical clock')
    yes=s.evidence.astype(bool)
    t=s.t
    touch=persistent(s.touch & yes,t,.033)
    grip=persistent(touch & s.wrap,t,.066)
    move=persistent(s.moving & yes,t,.033)
    air=persistent(s.clear & yes,t,.033)
    base=persistent(s.supported & yes,t,.066)
    phase=np.where(yes,0,-1)
    weight=np.zeros(n)
    notes=[[] for _ in range(n)]
    inferred=np.zeros(n,bool)
    # A gap may continue an established grip only if observations resume consistently.
    continuous=grip.copy()
    for a,b in segment(~grip):
        if a and b+1<n and t[b+1]-t[a-1]<=.135 and not (yes[a:b+1]&~s.near[a:b+1]).any():
            continuous[a:b+1]=True
            inferred[a:b+1]=True
    for a,b in segment(s.near & yes):
        notes[a].append('approach' if a and yes[a-1] else 'near_at_first_observation')
    for a,b in segment(touch):
        if not inferred[a] and not (a and continuous[a-1]):
            notes[a].append('touch_candidate' if a and yes[a-1] else 'contact_at_first_observation')
        phase[a:b+1]=1
        weight[a:b+1]=.25
    for a,b in segment(continuous):
        # First sustained contact can precede a hold. Expose the confirmation
        # delay separately instead of assigning both events to the first image.
        confirm=a if a==0 else min(b,int(np.searchsorted(t,t[a]+.066)))
        phase[confirm:b+1]=2
        weight[confirm:b+1]=1.
        start=a
        while start and t[a]-t[start-1]<.5 and touch[start-1] and not continuous[start-1]:
            start-=1
        if start<confirm:
            weight[start:confirm]=np.linspace(.15,1.,confirm-start,endpoint=False)
        notes[confirm].append('stable_grip_candidate' if a and yes[a-1] else 'hold_after_gap' if a else 'hold_at_first_observation')
        has_base=False
        airborne=False
        for i in range(a,b+1):
            if not grip[i]:
                continue
            if base[i]:
                has_base=True
                if airborne:
                    notes[i].append('set_down_candidate')
                    airborne=False
            if air[i] and move[i] and has_base and not airborne:
                notes[i].append('lift_candidate')
                airborne=True
                has_base=False
        # Contact loss is not a release unless the same hand is seen leaving.
        k=b+1
        while k<n and touch[k] and not continuous[k] and t[k]-t[b]<.5:
            k+=1
        if k+1<n and yes[k:k+2].all() and not touch[k:k+2].any() and not continuous[k]:
            notes[k].append('release_candidate')
            phase[b+1:k+1]=3
            weight[b+1:k+1]=np.linspace(1.,0.,k-b+1)[1:]
            l=k+1
            while l<n and yes[l] and not touch[l]:
                phase[l]=4
                l+=1
        elif k<n and not yes[k]:
            notes[k].append('tracking_lost')
    return phase,weight,notes,inferred


def read_track(path, rgb, n):
    info=json.loads((path/'track.json').read_text('utf-8'))
    if info['frames'] != n or info['sha256'] != checksum(rgb):
        raise ValueError('Object observations do not correspond to the input video')
    track=np.genfromtxt(path/'track.csv',delimiter=',',skip_header=1)
    if track.shape!=(n,8) or not np.array_equal(track[:,0],np.arange(n)):
        raise ValueError('Bad object frame ids')
    return track


def image_signals(d,track,h):
    t=track[:,1]
    if np.max(abs(t-np.arange(len(t))/float(d['fps'])))>.001:
        raise ValueError('Clock mismatch')
    center=track[:,2:4]
    wh=track[:,4:6]
    check=(track[:,6]>=.30)&(track[:,7]==0)
    visible=d['obs'][:,h]&d['valid'][:,h]&check
    fingers=d['uv'][:,h,1:,:].reshape(len(t),5,4,2)
    # Distance in object half-extents. Inflated silhouette includes the uncertain rim.
    rel=(fingers-center[:,None,None,:])/(wh[:,None,None,:]*.5)
    gaps=np.linalg.norm(np.maximum(abs(rel)-1,0),axis=-1)
    finger_gap=np.min(gaps[:,:,1:],axis=-1)
    count=(finger_gap<.4).sum(axis=1)
    near=np.min(finger_gap,axis=1)<1.15
    probability=np.nan_to_num(d['touch'][:,h]).reshape(-1)
    touching=near & (np.min(finger_gap,axis=1)<.23) & ((probability>.32)|(count>=2))
    wrap=touching & (count>=2) & ((probability>.58)|(count>=4))
    # No reliable depth in the monocular projection. Leave lift and set-down unscored.
    empty=np.zeros(len(t),bool)
    s=Signals(t,visible,near,touching,wrap,empty,empty,empty)
    return s,probability,count


def pack(job, folder, trackdir, side):
    start=time.perf_counter()
    h='LR'.index(side)
    d=np.load(folder/'Hands.npz',allow_pickle=False)
    valid=d['valid'][:,h]
    obs=d['obs'][:,h]
    n=len(valid)
    track=read_track(trackdir,job/'input.mp4',n)
    s,probability,count=image_signals(d,track,h)
    phase,grip,notes,inferred=classify(s)
    rows=[]
    for i in range(n):
        uv=track[i,2:4].tolist() if track[i,6] else None
        rows.append(dict(frame=i,time_s=round(float(s.t[i]),8),phase=int(phase[i]),grip=float(grip[i]),
                         valid=bool(valid[i]),observed=bool(obs[i]),object_uv=uv,
                         object_wh=track[i,4:6].tolist() if uv else None,object_confidence=float(track[i,6]),
                         truncated=bool(track[i,7]),events=notes[i],gap_inferred=bool(inferred[i]),
                         finger_count=int(count[i]),fah_touch=float(probability[i]) if obs[i] else None))
    summary=dict(side=side,fps=float(d['fps']),n=n,source='RGB + FlowLab 8.2 + 2D object ROI propagation',
                 limits='Contact and grip are estimates. No independent support height. Unknown phase = -1.',
                 observed=int(obs.sum()),filled=int((valid&~obs).sum()),missing=int((~valid).sum()),
                 possible_contact=segment(s.touch&s.evidence),grip=segment(phase==2),unknown=segment(phase<0),
                 times=[(i,e) for i,x in enumerate(notes) for e in x],seconds=time.perf_counter()-start)
    for path in (job/'input.mp4',folder/'Hands.npz',folder/'Performance.ahp',trackdir/'track.csv',Path(__file__)):
        summary[path.name]=checksum(path)
    return dict(summary=summary,frames=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job',type=Path)
    parser.add_argument('track',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--side',required=True,choices=['L','R'])
    args=parser.parse_args()
    result=pack(args.job,export_folder(args.job),args.track,args.side)
    with args.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(result['summary'],indent=2))
