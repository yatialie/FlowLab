"""Solve an anonymous interaction from one RGB or two synchronized, calibrated views."""
import argparse
import json
import time
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial.transform import Rotation
from input_data import load,sha
from silhouette import track
from slender import track_line
from geometry import props,hand_points,support_estimate
from events import classify


def solve(job,hands):
    views,size,shape=load(job,hands)
    fps,n=views[0]['fps'],views[0]['n']
    aspect=np.sort(size)
    detector=track_line if aspect[-1]/aspect[-2]>4. else track
    tracks=[detector(v) for v in views]
    world,rot,prop_obs,geometry=props(views,tracks,size,shape)
    rescued=np.array([any(r and r.get('recovery') for r in group)
                      for group in zip(*tracks)],bool)
    prop_obs[rescued]=False
    points,hand_obs=hand_points(views)
    phases,stats=zip(*(classify(views,tracks,h,points[:,h],world,rot,size,shape) for h in range(2)))
    rows=[]
    previous=None
    for i in range(n):
        pose=None
        if np.isfinite(world[i]).all():
            q=Rotation.from_matrix(rot[i]).as_quat()
            if previous is not None and q@previous<0:
                q=-q
            previous=q
            pose=np.r_[world[i],q].tolist()
        row=dict(pose=pose,prop='missing' if pose is None else 'observed' if prop_obs[i] else 'estimated')
        for h,name in enumerate('LR'):
            p=points[i,h]
            valid=np.isfinite(p).all()
            row[name]=dict(hand='missing' if not valid else 'observed' if hand_obs[i,h] else 'estimated',
                           points=p.tolist() if valid else None,phase=int(phases[h][i]) if valid else -1)
        rows.append(row)
    reasons=[]
    if rescued.any():
        reasons.append('首帧外观不稳定，使用局部轮廓、纹理配准或光流再定位。恢复轨迹均为推算。')
    if len(views)==1:
        reasons.append('单机相机空间估计，尺寸、深度和旋转有歧义，不能确认离地或落地。')
    if not prop_obs.all():
        reasons.append('道具存在估算或缺失帧，短间隔插值只用于连续显示。')
    if not hand_obs.all():
        reasons.append('手部含单机估算或不可见帧。')
    if shape=='cylinder':
        reasons.append('圆柱绕自身轴旋转不可辨。')
    status='partial' if reasons else 'ok'
    simultaneous=np.isfinite(world).all(-1)&np.isfinite(points).all((2,3)).any(1)
    if not simultaneous.any():
        status='rejected'
        reasons.append('缺乏可用的手部或道具轨迹。')
    report=dict(version=1,frames=n,fps=fps,space='world' if len(views)>1 else 'estimated',
                status=status,reasons=reasons,samples=rows)
    if len(views)==2 and status!='rejected':
        plane=support_estimate(world,rot,prop_obs,phases,size,shape,fps)
        if plane:
            report['support']=plane
    code={p.name:sha(p) for p in sorted(Path(__file__).resolve().parent.glob('*.py'))}
    diagnostics=dict(job_sha256=sha(job),code=code,views=[v['signature'] for v in views],geometry=geometry,
                     periods='start inclusive, end exclusive',hands=dict(zip('LR',stats)),
                     tracks=[[None if r is None else dict(center=r['center'].tolist(),
                        size=r['size'].tolist(),edge=r['edge'],score=r['score'],flow=r['flow'],
                        recovery=r.get('recovery'),boundary_fraction=r.get('boundary_fraction'),
                        flow_points=r.get('flow_points'),flow_difference=r.get('flow_difference'),
                        background_support=r['background'] is not None) for r in k] for k in tracks])
    return report,diagnostics


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('job','hands','out'):
        p.add_argument('--'+k,type=Path,required=True)
    opts=p.parse_args()
    opts.out.mkdir(parents=True,exist_ok=False)
    cv2.setNumThreads(1)
    start=time.perf_counter()
    try:
        result,debug=solve(opts.job,opts.hands)
    except (ValueError,FileNotFoundError,KeyError,TypeError) as error:
        reason='输入或几何校验失败，未交付可用轨迹。'+str(error)
        with (opts.out/'rejected.json').open('x',encoding='utf-8') as f:
            json.dump(dict(version=1,status='rejected',reasons=[reason]),f,ensure_ascii=False)
        print(reason)
        raise SystemExit(2)
    debug['seconds']=time.perf_counter()-start
    for name,data in (('evidence.json',debug),('solve.json',result)):
        with (opts.out/name).open('x',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    print(result['status'],result['frames'],debug['hands'],round(debug['seconds'],2))


if __name__=='__main__':
    main()
