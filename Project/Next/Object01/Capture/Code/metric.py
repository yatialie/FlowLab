"""Optional metric cylinder contacts for independently measured pose + hand tracks."""
from pathlib import Path
import argparse
import json
import numpy as np

from events import Signals,classify
from extract import checksum


def metric_signals(t, hand, bottom, axis, radius, height, floor_z=None, pad=.7):
    """World coordinates in cm, Z up. Contacts are finger-to-sidewall candidates only."""
    n=len(t)
    if hand.shape!=(n,21,3) or bottom.shape!=(n,3) or axis.shape!=(n,3):
        raise ValueError('Expected synchronized N x 21 x 3 hand and N x 3 axis and bottom')
    if not np.isfinite([radius,height,pad]).all() or min(radius,height,pad)<=0:
        raise ValueError('Invalid cylindrical geometry')
    length=np.linalg.norm(axis,axis=1)
    known=(length>.001)&np.isfinite(axis).all(1)&np.isfinite(bottom).all(1)&np.isfinite(hand).all((1,2))
    normal=axis/np.maximum(.001,length[:,None])
    p=hand[:,[4,8,12,16,20]]-bottom[:,None]
    axial=(p*normal[:,None]).sum(-1)
    cross=p-axial[...,None]*normal[:,None]
    r=np.linalg.norm(cross,axis=-1)
    u=cross/np.maximum(.001,r[...,None])
    distance=np.hypot(r-radius-pad,np.maximum(-axial,axial-height).clip(0))
    near=known&(distance.min(1)<5)
    at=distance<.55
    opposing=(u[:,1:]*u[:,:1]).sum(-1)<-.1
    wrapped=known&at[:,0]&((opposing&at[:,1:]).sum(1)>=2)
    # Relative motion in the cup axis. This model omits twist around the axis.
    move=np.zeros(n,bool)
    dt=np.diff(t)
    if np.any(dt<=0) or not np.isfinite(dt).all():
        raise ValueError('Physical timestamps required')
    center=bottom+normal*height*.5
    delta=np.diff(center,axis=0)
    speed=np.linalg.norm(delta,axis=1)/dt
    rel_speed=np.linalg.norm(np.diff(hand[:,0]-center,axis=0),axis=1)/dt
    move[1:]=(speed>2.)&(rel_speed<5.)&known[1:]&known[:-1]&(dt<.15)
    support=np.zeros(n,bool)
    clear=np.zeros(n,bool)
    if floor_z is not None:
        low_z=np.minimum(bottom[:,2],bottom[:,2]+normal[:,2]*height)
        clearance=low_z-radius*np.sqrt(np.maximum(0,1-normal[:,2]**2))-floor_z
        support=known&(abs(clearance)<.45)
        clear=known&(clearance>1.0)
    return Signals(np.asarray(t),known,near,known&at.any(1),wrapped,move,clear,support)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--radius',type=float,required=True)
    p.add_argument('--height',type=float,required=True)
    p.add_argument('--floor-z',type=float)
    a=p.parse_args()
    data=np.load(a.source,allow_pickle=False)
    s=metric_signals(data['t'],data['joints_cm'],data['bottom_cm'],data['axis'],a.radius,a.height,a.floor_z)
    phase,weight,notes,bridge=classify(s)
    result=dict(input_sha256=checksum(a.source),units='cm',radius=a.radius,height=a.height,floor_z=a.floor_z,
                rows=[dict(frame=i,t=float(t),observed_input=bool(s.evidence[i]),phase=int(phase[i]),
                           grip=float(weight[i]),inferred=bool(bridge[i]),events=notes[i]) for i,t in enumerate(s.t)])
    with a.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,allow_nan=False,indent=2)
