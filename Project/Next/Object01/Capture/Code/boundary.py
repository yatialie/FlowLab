"""Offline support transitions and game-authority suggestions from stereo observations.

No input event labels. Positions are in centimetres, with gravity along -Z.
The same boundary estimator runs forward at pickup and backward at placement.
"""
import argparse
import csv
from dataclasses import dataclass, asdict
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


@dataclass(frozen=True)
class Policy:
    contact_s: float=.065
    support_s: float=.150
    change_s: float=.100
    clear_s: float=.120
    ambiguity_s: float=.20
    noise_floor_cm: float=.05
    noise_multiplier: float=4.
    min_travel_cm: float=.20
    max_still_wrist_speed_cm_s: float=12.
    max_gap_s: float=.095


def spans(mask):
    diff=np.diff(np.r_[False,mask,False].astype(int))
    return list(zip(np.flatnonzero(diff==1),np.flatnonzero(diff==-1)-1))


def sustained(mask,t,duration):
    keep=np.zeros(len(mask),bool)
    for i,j in spans(mask):
        if t[j]-t[i]>=duration-1e-7:
            keep[i:j+1]=True
    return keep


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def load(directory):
    manifest=json.loads((directory/'summary.json').read_text('utf-8'))
    for name in ('series.csv','rays.npz'):
        if digest(directory/name)!=manifest['artifacts'][name]:
            raise ValueError('Input differs from the frozen recognition output')
    with np.load(directory/'rays.npz',allow_pickle=False) as d:
        x=dict(t=d['time'],p=d['object_cm'],w=d['joints_cm'][:,0],
               seen=d['observed_a']&d['observed_b'],touch=d['hand_contact'],
               wrap=d['grasp'],coherent=d['coherent'])
    with (directory/'series.csv').open(encoding='ascii',newline='') as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=len(x['t']) or any(int(r['frame'])!=i or abs(float(r['time_s'])-x['t'][i])>.0001
                                      for i,r in enumerate(rows)):
        raise ValueError('Unaligned observations')
    x['near']=np.array([r['near']=='1' for r in rows])
    x['seen']&=np.array([r['object_source']=='stereo' and r['wrist_source']=='stereo' for r in rows])
    return x


def interval(i,j,t):
    return {'frames':[int(i),int(j)],'seconds':[round(float(t[i]),7),round(float(t[j]),7)]}


def stationary(x,y,policy):
    delta=np.diff(np.r_[x,y])
    # Ignore the one artificial join between the two independent support levels.
    delta=np.delete(delta,len(x)-1)
    sigma=1.4826*np.median(np.abs(delta-np.median(delta)))/np.sqrt(2)
    threshold=max(policy.noise_floor_cm,policy.noise_multiplier*sigma)
    return float(sigma),float(threshold)


def transition(t,p,w,observed,held,coherent,edge,limit,band,policy):
    """From a stationary end towards a verified excursion, find first supported departure."""
    z=p[:,2]
    search_start=max(0,int(np.searchsorted(t,t[edge]-policy.ambiguity_s)))
    travel=max(policy.min_travel_cm,3*band)
    for i in range(search_start,min(limit+1,len(t)-1)):
        before=np.searchsorted(t,t[i]-policy.support_s,side='right')-1
        after=np.searchsorted(t,t[i]+policy.change_s-1.e-7)
        # A shallow lift can take more than the minimum persistence interval.
        # Extend the trend window without moving the candidate towards the apex.
        while (before>=0 and before<i and after<len(t)-1 and t[after]-t[i]<policy.ambiguity_s and
               z[after]-np.median(z[before:i])<travel):
            after+=1
        if before<0 or after>=len(t) or not observed[before:after+1].all():
            continue
        if np.diff(t[before:after+1]).max()>policy.max_gap_s:
            continue
        support=z[before:i]
        reference=np.median(support)
        if len(support)<3 or np.ptp(support)>2*band or abs(support[-1]-reference)>band:
            continue
        if z[i]-reference<=band:
            continue
        future=z[i:after+1]
        if future.min()<reference+band*.5 or future[-1]-reference<travel:
            continue
        if (np.diff(future)<-band).any() or np.sum(np.diff(future)>0)<2:
            continue
        if not held[i:after+1].any() or not coherent[i:after+1].any():
            continue
        a=p[after]-p[i-1]
        b=w[after]-w[i-1]
        if np.linalg.norm(b)<band or np.dot(a,b)<.5*np.linalg.norm(a)*np.linalg.norm(b):
            continue
        return dict(index=int(i),support_z_cm=float(reference),departure_mm=float(10*(z[i]-reference)),
                    trend_mm=float(10*(future[-1]-reference)))
    return None


def recommend(t,p,w,valid,anchor,level,band,policy,forward):
    """Locate continuous, supported near-stationary relative motion around a handover."""
    distance=np.linalg.norm(np.diff(w-p,axis=0),axis=1)
    step=distance/np.diff(t)
    # Use only observations on the supported side of the proposed switch.
    speed=np.r_[np.inf,step] if forward else np.r_[step,np.inf]
    allowed=valid&(np.abs(p[:,2]-level)<=band)&(speed<policy.max_still_wrist_speed_cm_s)
    allowed&=(np.arange(len(t))<=anchor if forward else np.arange(len(t))>=anchor)
    nearby=np.where(allowed & (np.abs(t-t[anchor])<=policy.support_s))[0]
    if not len(nearby):
        return None
    j=int(nearby[-1] if forward else nearby[0])
    if not valid[min(j,anchor):max(j,anchor)+1].all():
        return None
    i=j
    while 0<=i+(-1 if forward else 1)<len(t):
        k=i+(-1 if forward else 1)
        if not allowed[k] or abs(t[k]-t[i])>policy.max_gap_s:
            break
        i=k
    if i==j:
        return None
    return dict(**interval(min(i,j),max(i,j),t),recommended_frame=j,
                recommended_s=round(float(t[j]),7))


def estimate(t,p,w,seen,near,touch,wrap,coherent,policy=Policy()):
    n=len(t)
    if (n<4 or not np.isfinite(t).all() or np.any(np.diff(t)<=0) or p.shape!=(n,3) or w.shape!=(n,3)
            or any(arr.shape!=(n,) for arr in (seen,near,touch,wrap,coherent))):
        raise ValueError('Invalid clocks or channel lengths')
    good=seen&np.isfinite(p).all(1)&np.isfinite(w).all(1)
    far=sustained(good&~near&~touch,t,policy.contact_s)
    held=sustained(good&near&touch&wrap,t,policy.contact_s)
    def uncertain(reason,lo=0,hi=n-1,**extra):
        return dict(status='uncertain',reason=reason,possible_interval=interval(lo,hi,t),
                    departure=None,return_to_support=None,attach=None,detach=None,**extra)
    if not held.any():
        return uncertain('no_sustained_grasp')
    first,last=np.flatnonzero(held)[[0,-1]]
    before=np.flatnonzero(far&(t<t[first]))
    after=np.flatnonzero(far&(t>t[last]))
    if not len(before) or not len(after):
        return uncertain('no_visible_approach_or_withdrawal')
    a,b=before[-1],after[0]
    if far[first:last+1].any():
        return uncertain('ambiguous_or_multiple_holds',a,b)
    front=np.flatnonzero(good&(t<=t[a])&(t>=t[a]-policy.support_s-.001))
    tail=np.flatnonzero(good&(t>=t[b])&(t<=t[b]+policy.support_s+.001))
    if min(len(front),len(tail))<3 or min(np.ptp(t[front]),np.ptp(t[tail]))<policy.support_s*.60:
        return uncertain('insufficient_stationary_baseline',a,b)
    z=p[:,2]
    sigma,band=stationary(z[front],z[tail],policy)
    start=float(np.median(z[front]))
    end=float(np.median(z[tail]))
    evidence=dict(noise_mm=10*sigma,threshold_mm=10*band,
                  initial_z_cm=start,final_z_cm=end,grasp=interval(first,last,t))
    if (max(np.ptp(z[front]),np.ptp(z[tail]))>2*band or
            max(np.linalg.norm(np.ptp(p[front],axis=0)),np.linalg.norm(np.ptp(p[tail],axis=0)))>4*band):
        return uncertain('moving_or_noisy_support',a,b,evidence=evidence)
    # Separate the proof of a cycle from the much smaller edge threshold.
    high=sustained(held&(z>max(start,end)+max(policy.min_travel_cm,3*band)),t,policy.clear_s)
    if not high.any():
        return uncertain('no_sustained_clearance',a,b,evidence=evidence)
    left,right=np.flatnonzero(high)[[0,-1]]
    evidence['raised']=interval(left,right,t)
    if sustained(good&(z<min(start,end)+band),t,policy.support_s)[left:right+1].any():
        return uncertain('multiple_excursions',a,b,evidence=evidence)
    if max(np.diff(t[good&(t>=t[a])&(t<=t[b])]))>policy.max_gap_s:
        return uncertain('observation_gap',a,b,evidence=evidence,
                         departure_range=interval(a,left,t),return_range=interval(right,b,t))
    forward=transition(t,p,w,good,held,coherent,first,left,band,policy)
    backward=transition(t[-1]-t[::-1],p[::-1],w[::-1],good[::-1],held[::-1],
                        coherent[::-1],n-1-last,n-1-right,band,policy)
    if not forward or not backward:
        return uncertain('ambiguous_boundary_or_unconfirmed_comotion',a,b,
                         departure_range=interval(a,left,t),return_range=interval(right,b,t),
                         evidence=evidence)
    u=forward.pop('index')
    v=n-backward.pop('index')
    if not a<u<v<b:
        return uncertain('nonphysical_order',a,b,evidence=evidence)
    attach=recommend(t,p,w,held,u-1,forward['support_z_cm'],band,policy,True)
    detach=recommend(t,p,w,held,v,backward['support_z_cm'],band,policy,False)
    unresolved={}
    if not attach:
        unresolved['attach']=interval(a,u,t)
    if not detach:
        unresolved['detach']=interval(v,b,t)
    return dict(status='candidate',evidence=evidence,
                departure=dict(**interval(u-1,u,t),frame=u,**forward),
                return_to_support=dict(**interval(v-1,v,t),frame=v,**backward),
                attach=attach,detach=detach,uncertain_windows=unresolved)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('out',type=Path)
    args=cli.parse_args()
    start=time.perf_counter()
    data=load(args.source)
    result=estimate(**data)
    facts=dict(source={k:digest(args.source/k) for k in ('rays.npz','series.csv','summary.json')},
               code_sha256=digest(Path(__file__)),policy=asdict(Policy()),command=sys.argv,
               duration_s=time.perf_counter()-start,frames=len(data['t']),result=result,
               assumptions='One upright rigid object, visible hand approach and withdrawal, stable support before and after.',
               limits='Rim movement and game-control windows. No measured skin pressure, base contact or game ownership.')
    args.out.mkdir(parents=True,exist_ok=False)
    payload=json.dumps(facts,indent=2,allow_nan=False)
    (args.out/'boundary.json').write_text(payload,encoding='utf-8')
    print(payload)


if __name__=='__main__':
    main()
