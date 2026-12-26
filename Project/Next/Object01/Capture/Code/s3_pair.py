"""Synchronized calibrated pair. Single-view hands and colour tracks are immutable."""
import argparse
import csv
import json
from pathlib import Path
import sys
import time
import numpy as np

from audit import segment
from pair import View,intersect
from cycle import cycle,filtered_xyz,persistent
from extract import checksum


def camera_yaw(a):
    forward=a.R[0,:,0]
    return float(np.degrees(np.arctan2(forward[1],forward[0])))


def flow(cam):
    """Require consistent image motion of the object and local palm in a fixed view."""
    t=cam.sig2d.t
    palm=cam.uv[:,[0,5,9,13,17]].mean(1)
    center=cam.track[:,2:4]
    radius=np.linalg.norm(cam.track[:,4:6],axis=1)*.5
    result=np.zeros(len(t),bool)
    for i in np.flatnonzero(cam.good&cam.obs):
        roi=(abs(t-t[i])<.14)&cam.good&cam.obs
        k=np.flatnonzero(roi)
        if len(k)<3:
            continue
        dp=palm[k[-1]]-palm[k[0]]
        dc=center[k[-1]]-center[k[0]]
        step=np.linalg.norm(dc)
        scale=np.median(radius[k])
        agree=dp@dc>np.linalg.norm(dp)*step*.55
        result[i]=agree and step>.18*scale and np.linalg.norm(dp-dc)<.55*scale+.4*step
    return result


def number(x):
    return round(float(x),6) if np.isfinite(x) else ''


def cylinder_evidence(points,centres,radius,valid):
    # Two estimated distal joints per finger. The local cylinder is an
    # orientation/extent prior, not a measurement of the lower body or handle.
    delta=points[:,1:].reshape(-1,5,4,3)[:,:,2:]-centres[:,None,None,:]
    radial=np.linalg.norm(delta[...,:2],axis=-1)
    direction=delta[...,:2]/np.maximum(.001,radial[...,None])
    usable=np.isfinite(radial)&(delta[...,2]<.30*radius)&(delta[...,2]>-3*radius)
    # A nominal pad radius and uncertainty band avoid treating deep penetration
    # as a good contact. A grasp must oppose the thumb with other digits.
    close=usable&(np.abs(radial-radius-.7)<1.40)
    tips=close.any(axis=2)
    opposed=np.sum(direction[:,1:,-1]*direction[:,0:1,-1],axis=-1)<-.15
    known=valid&np.isfinite(points[:,0]).all(1)&np.isfinite(radial[:,0,-1])&(np.isfinite(radial[:,:,-1]).sum(axis=1)>=3)
    near=known&((radial<radius+6.)&usable).any(axis=(1,2))
    touch=known&tips.any(axis=1)
    wrap=known&tips[:,0]&((opposed&tips[:,1:]).sum(axis=1)>=2)
    return known,near,touch,wrap,tips


def solve(a,b,side,out,radius,circle):
    start=time.perf_counter()
    t=a.sig2d.t
    if len(b.sig2d.t)!=len(t) or not np.allclose(b.sig2d.t,t,atol=.0001):
        raise ValueError('Views are not synchronous')
    for view in [a,b]:
        if np.ptp(view.pos,axis=0).max()>.05 or np.ptp(view.R,axis=0).max()>.0005:
            raise ValueError('Co-motion module needs static cameras')
    pos,gap=intersect(a,b)
    # Both optical projections come from the SAME fitted ring. Intersecting
    # them a second time would yield a misleading zero ray disagreement.
    observed=np.genfromtxt(circle,delimiter=',',skip_header=1)
    if (observed.shape!=(len(t),10) or not np.array_equal(observed[:,0],np.arange(len(t)))
            or not np.allclose(t,observed[:,1],atol=.0001)):
        raise ValueError('Ring clock mismatch')
    obj=observed[:,2:5]
    if not np.array_equal(np.isfinite(obj).all(1),observed[:,5].astype(bool)):
        raise ValueError('Ring position mask mismatch')
    for view in (a,b):
        if not np.allclose(view.project(obj[:,None])[:,0],view.track[:,2:4],equal_nan=True):
            raise ValueError('Motion and optical ring tracks differ')
    wrist=filtered_xyz(t,pos[:,0])
    xyz=filtered_xyz(t,obj)
    sa,sb=a.sig2d,b.sig2d
    raw=np.isfinite(obj).all(1)
    evidence,near,touch,wrap,tips=cylinder_evidence(pos,xyz,radius,raw)
    side_id='LR'.index(side)
    support=np.maximum(np.nan_to_num(a.d['touch'][:,side_id]),np.nan_to_num(b.d['touch'][:,side_id]))
    touch &= (support>.3)|(tips.sum(1)>=2)
    wrap &= touch
    coherent=flow(a)|flow(b)
    result=cycle(t,xyz,near,touch,wrap,evidence,coherent,raw)
    phase=result['phase']
    notes=result['notes']
    weight=result['grip']
    bridge=result['inferred']
    out.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(out/'rays.npz',joints_cm=pos,object_cm=obj,hand_ray_gap_cm=gap,
                        rim_edge_error_px=observed[:,8:10],time=t,observed_a=a.obs,observed_b=b.obs,
                        filtered_object_cm=xyz,filtered_wrist_cm=wrist,digit_proximity=tips,
                        hand_contact=touch,grasp=wrap,coherent=coherent)
    with (out/'series.csv').open('x',newline='',encoding='ascii') as f:
        w=csv.writer(f)
        w.writerow(('frame time_s direct_a direct_b paired_joints object_x_cm object_y_cm object_z_cm '
                    'object_ray_gap_cm phase grip inferred events dx dy dz object_source hand_source '
                    'wrist_x_cm wrist_y_cm wrist_z_cm touch_a touch_b support_gap_cm side '
                    'near wrap coherent raised resting wrist_source contact_3d tip_count '
                    'edge_error_px_a edge_error_px_b').split())
        for i in range(len(t)):
            object_source='stereo' if raw[i] else 'inferred' if np.isfinite(xyz[i]).all() else 'missing'
            hand_source=('stereo' if a.obs[i] and b.obs[i] else 'A' if a.obs[i] else 'B' if b.obs[i] else
                         'inferred' if a.d['valid'][i,'LR'.index(side)] or b.d['valid'][i,'LR'.index(side)] else 'missing')
            wrist_source='stereo' if np.isfinite(pos[i,0]).all() else 'inferred' if np.isfinite(wrist[i]).all() else 'missing'
            w.writerow([i,round(t[i],7),int(a.obs[i]),int(b.obs[i]),np.isfinite(pos[i,:,0]).sum(),
                        *map(number,xyz[i]),'',phase[i],number(weight[i]),int(bridge[i]),
                        '|'.join(notes[i]),*map(number,result['delta'][i]),object_source,hand_source,
                        *map(number,wrist[i]),int(sa.touch[i]) if sa.evidence[i] else '',
                        int(sb.touch[i]) if sb.evidence[i] else '',number(result['delta'][i,2]),side,
                        int(near[i]),int(wrap[i]),int(coherent[i]),int(result['raised'][i]),
                        int(result['resting'][i]),wrist_source,int(touch[i]) if evidence[i] else '',int(tips[i].sum()),
                        *map(number,observed[i,8:10])])
    result=dict(frames=len(t),fps=float(a.d['fps']),side=side,view_a=a.sig,view_b=b.sig,
                camera_a_yaw_deg=camera_yaw(a),camera_b_yaw_deg=camera_yaw(b),
                direct_a=int(a.obs.sum()),direct_b=int(b.obs.sum()),any_direct=int((a.obs|b.obs).sum()),
                both_direct=int((a.obs&b.obs).sum()),accepted_joints=int(np.isfinite(pos[:,:,0]).sum()),
                accepted_wrist=segment(np.isfinite(pos[:,0,0])),accepted_object=segment(raw),
                missing_wrist=segment(~np.isfinite(wrist[:,0])),missing_object=segment(~np.isfinite(xyz[:,0])),
                grip=segment(phase==2),phase_missing=segment(phase<0),inferred=segment(bridge),
                support_center_cm=result['base'].tolist() if result['base'] is not None else None,
                raised=segment(result['raised']),resting=segment(result['resting']),
                stable_air=segment(persistent(result['raised']&(result['speed']<3.)&raw&(phase==2),t,.2)),
                circle_sha256=checksum(circle),
                events=[(i,s) for i,row in enumerate(notes) for s in row],
                radius_cm=radius,reference='cup rim centre, UE world cm, +Z up',
                note='Joint fit of the same rim in two images. Reprojection ray gap is not an independent accuracy metric. Relative height uses initial stationary rim position. No measured force or release time.',
                elapsed_s=time.perf_counter()-start,
                algorithms={p:checksum(Path(__file__).with_name(p)) for p in ['cycle.py','events.py','pair.py','s3_pair.py']},
                artifacts={p:checksum(out/p) for p in ['series.csv','rays.npz']},command=sys.argv)
    (out/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['view_a','view_b','algorithms','artifacts','command']},indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['job_a','track_a','camera_a','job_b','track_b','camera_b','out']:
        p.add_argument(key,type=Path)
    p.add_argument('--side',required=True,choices=['L','R'])
    args=p.parse_args()
    a=View(args.job_a,args.track_a,args.camera_a,args.side)
    b=View(args.job_b,args.track_b,args.camera_b,args.side)
    info=[json.loads((k/'track.json').read_text('utf-8')) for k in (args.track_a,args.track_b)]
    if any(x['calibration_sha256']!=checksum(c) for x,c in zip(info,[args.camera_a,args.camera_b])):
        raise ValueError('Calibration mismatch')
    radius=float(info[0]['estimated_radius_cm'])
    if radius!=info[1]['estimated_radius_cm'] or not .5<radius<50:
        raise ValueError('Mismatched scales')
    if args.track_a.parent.resolve()!=args.track_b.parent.resolve():
        raise ValueError('Both cameras must come from the same fit')
    solve(a,b,args.side,args.out,radius,args.track_a.parent/'circle.csv')


if __name__=='__main__':
    main()
