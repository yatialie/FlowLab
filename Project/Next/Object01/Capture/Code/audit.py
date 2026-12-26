"""Verify an independent RGB -> 8.2 export without access to scoring data."""
import argparse
import csv
import json
from pathlib import Path
import struct
import subprocess

import numpy as np
from extract import checksum


def segment(mask):
    edges = np.diff(np.r_[False,mask,False].astype(int))
    return [[int(i),int(j-1)] for i,j in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1))]


def export_folder(job):
    hit, = (job/'UserRuns').glob('Near-*/Export')
    return hit


def check(job):
    folder = export_folder(job)
    run = json.loads((job/'run.json').read_text('utf-8'))
    rgb = job/'input.mp4'
    assert run['exit'] == 0 and checksum(rgb) == run['input_sha256']
    original = Path(run['source'])
    assert checksum(original) == run['source_sha256']
    source_info = json.loads((folder.parent/'input.json').read_text('utf-8'))
    assert source_info['hash'] == run['input_sha256']
    frames = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                          '-show_entries','frame=best_effort_timestamp_time','-of','json',str(rgb)]))['frames']
    pts = np.array([float(x['best_effort_timestamp_time']) for x in frames])
    ahp = folder/'Performance.ahp'
    data = np.load(folder/'Hands.npz',allow_pickle=False)
    with ahp.open('rb') as f:
        magic,version,n,bones,fps,fov,aspect,_ = struct.unpack('<4siiiffff',f.read(32))
        assert (magic,version,bones) == (b'AHP1',1,66)
        names = [f.read(32).rstrip(b'\0').decode('ascii') for _ in range(bones)]
        table = np.fromfile(f,'<f4').reshape(n,1+7*bones)
    assert len(pts)==n==len(data['valid']) and np.isfinite(table).all()
    assert abs(fps-float(data['fps'])) < .0001
    error = np.abs(pts-pts[0]-np.arange(n)/fps)
    assert error.max() < .1/fps
    assert np.abs(np.linalg.norm(table[:,1:].reshape(n,bones,7)[:,:,3:],axis=-1)-1).max() < .002
    a,b = data['obs'],data['valid']
    assert not (a & ~b).any()
    states = np.where(a,'detected',np.where(b,'inferred','missing'))
    summary = {}
    for h, side in enumerate('LR'):
        summary[side] = {state:dict(frames=int((states[:,h]==state).sum()),
                      intervals_inclusive=segment(states[:,h]==state)) for state in ('detected','inferred','missing')}
    out = dict(command=run['command'], source_sha256=run['source_sha256'], input_sha256=run['input_sha256'],
               processed_seconds=run['seconds'], movie_seconds=n/fps, frames=n, fps=fps, horizontal_fov=fov,
               aspect=aspect, max_pts_delta_ms=float(error.max()*1000), bones=bones, states=summary,
               artifacts={x.name:checksum(x) for x in (ahp,folder/'Hands.npz',folder/'RigTargets.npz')},
               algorithm={k:run[k] for k in ['worker','engine']},folder=str(folder),
               blank_intervals=segment(~b.any(1)), names=names)
    with (job/'timeline.csv').open('x',encoding='ascii',newline='') as f:
        w=csv.writer(f)
        w.writerow('frame pts_s output_s left right risk_L risk_R'.split())
        for i,row in enumerate(states):
            w.writerow([i,pts[i],i/fps,*row,*data['risk'][i]])
    (job/'check.json').open('x',encoding='utf-8').write(json.dumps(out,indent=2,ensure_ascii=False))
    print(json.dumps(summary,indent=1))
    print(folder)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('job',type=Path)
    check(p.parse_args().job.resolve())
