"""Read-only UI04 export adapter. Preserve physical timestamps separately from preview ticks."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np


JOINTS = ['wrist'] + [f'{digit}{i}' for digit in ('thumb', 'index', 'middle', 'ring', 'pinky')
                      for i in range(1, 5)]
FIELDS = 'frame,time_s,sensor_frame,valid,depth_state'.split(',')


def checksum(path):
    sha = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            sha.update(block)
    return sha.hexdigest()


def read_take(path, side, first):
    d = np.load(path, allow_pickle=False)
    ids, t = d['frameId'].astype(int), d['time']
    if np.any(np.diff(ids) <= 0) or np.any(np.diff(t) <= 0) or not np.isfinite(t).all():
        raise ValueError('Non-monotonic frame ids or timestamps')
    j = 0 if side == 'L' else 1
    origin_id = 0 if first is None else int(np.flatnonzero(ids == first)[0])
    # UI04 stores world points in right-handed ARKit metres, optical camera +Z forward.
    # Keep gravity vertical. UE left-handed basis is forward, right, up.
    up = np.array([0., 1., 0.])
    x = d['R'][origin_id, :, 2].copy()
    x[1] = 0
    if np.linalg.norm(x) < 1e-5:
        raise ValueError('Selected reference looks vertically up/down')
    x /= np.linalg.norm(x)
    basis = np.column_stack((x, np.cross(x, up), up))
    center = d['camera_center_m']
    origin = center[origin_id]
    joints = (d['world_m'][:, j]-origin) @ basis * 100
    camera = d['camera_m'][:, j, :, :][..., [2, 0, 1]] * [100, 100, -100]
    valid = d['valid'][:, j].astype(bool) & np.isfinite(joints).all(axis=(1, 2))
    inferred = d['wrist_inferred'][:, j].astype(bool) if 'wrist_inferred' in d else np.zeros_like(valid)
    return dict(ids=ids, time=t, depth=d['depth_state'][:, j], valid=valid, inferred=inferred,
                joints=joints, camera=camera, R=d['R'], K=d['K'], center=center,
                origin=origin, basis=basis, playback=d['playback_index'].astype(int))


def clip_selection(d, first, last):
    idx = d['playback']
    choose = (d['ids'][idx] >= first) & (d['ids'][idx] <= last)
    ticks = np.flatnonzero(choose)
    if not len(ticks) or d['ids'][idx[ticks[0]]] != first or d['ids'][idx[ticks[-1]]] != last:
        raise ValueError('Clip boundaries are not on the playback grid')
    return ticks


def record(d, i, n, fps):
    return [n, round(n/fps, 8), int(d['ids'][i]), int(d['valid'][i]), int(d['depth'][i])]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('task', type=Path, help='UI04 task directory containing input.zip and Run')
    p.add_argument('out', type=Path)
    p.add_argument('--side', choices=['L', 'R'], required=True)
    p.add_argument('--first', type=int, required=True)
    p.add_argument('--last', type=int, required=True)
    a = p.parse_args()
    run = a.task/'Run'
    src = run/'Export'/'Capture.npz'
    movie = run/'constant.mp4'
    info = json.loads((run/'input.json').read_text('utf-8-sig'))
    fps = float(info['fps'])
    hashes = {f.name:checksum(f) for f in (a.task/'input.zip', src, movie)}
    if hashes['input.zip'] != info['hash']:
        raise ValueError('UI04 origin signature mismatch')
    d = read_take(src, a.side, a.first)
    if len(d['time']) != info['originalFrames'] or len(d['playback']) != info['frames']:
        raise ValueError('UI04 clock length mismatch')
    ticks = clip_selection(d, a.first, a.last)
    indices = d['playback'][ticks]
    a.out.mkdir(parents=True, exist_ok=False)
    for name, xyz in (('hand', d['joints']), ('camera', d['camera'])):
        with (a.out/(name+'.csv')).open('x', newline='', encoding='ascii') as f:
            w = csv.writer(f)
            w.writerow(FIELDS + [j+'_'+ax for j in JOINTS for ax in 'xyz'])
            for n, i in enumerate(indices):
                pts = [round(x, 6) for x in xyz[i].ravel()] if d['valid'][i] else ['']*63
                w.writerow(record(d, i, n, fps) + pts)
    with (a.out/'clock.csv').open('x', newline='', encoding='ascii') as f:
        w = csv.writer(f)
        w.writerow(FIELDS+['playback_frame','sensor_time_s','elapsed_sensor_s','hand_source'])
        for n, i in enumerate(indices):
            source = ('missing' if not d['valid'][i] else 'repeated' if ticks[n] > 0 and
                      i == d['playback'][ticks[n]-1] else 'inferred' if d['inferred'][i] else 'observed')
            w.writerow(record(d, i, n, fps)+[ticks[n], d['time'][i], d['time'][i]-d['time'][indices[0]], source])
    dest = a.out/'Source.mp4'
    subprocess.run(['ffmpeg','-v','error','-nostdin','-threads','3','-i',str(movie),'-an','-vf',
                    f'trim=start_frame={ticks[0]}:end_frame={ticks[-1]+1},setpts=PTS-STARTPTS',
                    '-c:v','libx264','-threads','3','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',
                    '-movflags','+faststart',str(dest)], check=True)
    probe = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                       '-count_frames','-show_entries','stream=nb_read_frames,duration,r_frame_rate',
                       '-of','json',str(dest)]))['streams'][0]
    if int(probe['nb_read_frames']) != len(indices) or abs(float(probe['duration'])-len(indices)/fps) > .001:
        raise ValueError('Rendered clip clock mismatch')
    result = dict(side=a.side, source=a.task.name, first=a.first, last=a.last, fps=fps, frames=len(indices),
                  first_tick=int(ticks[0]), last_tick=int(ticks[-1]), probe=probe, input_sha256=hashes,
                  output_sha256={f.name:checksum(f) for f in sorted(a.out.iterdir()) if f.is_file()},
                  units='cm', basis_columns=d['basis'].tolist(), origin_m=d['origin'].tolist(),
                  max_clock_delta_ms=float(abs(d['time'][indices]-d['time'][indices[0]]-
                                               np.arange(len(indices))/fps).max()*1000))
    (a.out/'clip.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
