"""Read only closed recordings and compare the UE readback against the transferred clip."""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from contract import global_bones, inspect, require
from stage import digest


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def errors(actual, expected, mask):
    a, b = actual[mask], expected[mask]
    if not len(a):
        return None
    mm = np.linalg.norm(a[..., :3]-b[..., :3], axis=-1)*10.
    aq, bq = Rotation.from_quat(a[..., 3:]), Rotation.from_quat(b[..., 3:])
    deg = np.rad2deg((aq.inv()*bq).magnitude())
    require(mm.max() < .05 and deg.max() < .02, f'Readback mismatch {mm.max()} mm, {deg.max()} degrees')
    return dict(max_mm=float(mm.max()), max_deg=float(deg.max()), samples=int(len(a)))


def controls(data, state, src):
    keys = [r['key'] for r in state]
    require('X' in keys and 'R' in keys and 'E_ignored' in keys, 'Missing abort/reset/ignored input')
    require('E_ignored' in [r['key'] for r in state if r['paused'] == '1'], 'E while paused was not rejected')
    for i, row in enumerate(state):
        if row['paused'] == '1':
            require(i > 0 and src[i] == src[i-1], 'Paused clock advanced')
        if row['key'] in ('R', 'X'):
            require(src[i] == 0 and row['mode'] == 'READY', 'Abort/reset did not restore start')
    start = keys.index('E', keys.index('X')+1)
    end = next(i for i in range(start, len(state)) if state[i]['mode'] == 'DONE')
    sequence = src[start:end+1]
    require(sequence[0] == 0 and sequence[-1] == data['frames']-1 and np.isin(np.diff(sequence), [0,1]).all(),
            'Controlled take skipped or reordered frames')
    gates = [int(src[i]) for i in range(start, end) if state[i]['mode'] == 'WAIT'
             and (i == start or state[i-1]['mode'] != 'WAIT')]
    resumed = [int(src[i]) for i in range(start+1, end+1) if state[i-1]['mode'] == 'WAIT'
               and state[i]['key'] == 'E']
    require(gates == resumed == data['controls']['wait_frames'], 'Gate entry / resume mismatch')
    # A start command is distinct from continuing at a gate. A gate can be unowned
    # or at an endpoint, so test actual continued source steps and owner evidence separately.
    midclip, owned = [], []
    for i in range(start+1,end+1):
        if state[i-1]['mode'] != 'WAIT' or state[i]['key'] != 'E':
            continue
        at = int(src[i])
        require(src[i-1]==at and state[i]['mode']!='WAIT', 'Resume input did not leave the gate')
        if 0 < at < data['frames']-1:
            require(i<end and src[i+1]==at+1, 'Source clock did not continue after E')
            midclip.append(at)
            if state[i-1]['owner'] in ('L','R','LR'):
                owned.append(at)
    restart = keys.index('E', end+1)
    require(src[restart] == 0 and keys[-1] == 'R', 'Replay after completion failed')
    result = dict(complete_output_range=[start, end], wait_source_frames=gates, resumed=resumed,
                ignored=keys.count('E_ignored'), aborts=keys.count('X'), resets=keys.count('R'),
                pause_frames=sum(row['paused'] == '1' for row in state))
    if 'support_source' in state[0]:
        # The new recording format also reports exactly which kinds of controls were exercised.
        result.update(start_by_e='passed', midclip_continue='passed' if midclip else 'not_tested',
                      held_continue='passed' if owned else 'not_tested',
                      midclip_frames=midclip, owned_wait_frames=owned,
                      no_wait_frames=not bool(gates))
    return result


def media(out, count, fps, dims):
    cv2.setNumThreads(1)
    reader = cv2.VideoCapture(str(out/'UE.mp4'))
    require(reader.isOpened() and abs(reader.get(cv2.CAP_PROP_FPS)-fps) <= max(1e-4, fps*1e-6),
            'Encoded FPS mismatch')
    peak = 0.
    try:
        for i in range(count):
            ok, image = reader.read()
            original = cv2.imread(str(out/f'{i:06d}.jpg'))
            require(ok and original is not None and original.shape == image.shape and image.shape[1::-1] == dims,
                    f'Frame dimensions or missing media at F{i}')
            error = float(cv2.absdiff(image, original).mean())
            peak = max(error, peak)
            require(error < 6, f'Encoded RGB deviation at F{i}: {error}')
        require(not reader.read()[0], 'Unexpected extra encoded frames')
    finally:
        reader.release()
    return peak


def support_check(plane, obj, xyz, rows):
    if not plane:
        require(all(not row.get('support_source') and not row.get('support_clearance_cm') for row in rows),
                'Unexpected support')
        return None
    require(all(row['support_source'] == plane['source'] for row in rows), 'Support source changed')
    visible = np.array([row['visible']=='1' for row in rows])
    require(all((row['support_clearance_cm'] != '') == flag for row, flag in zip(rows, visible)),
            'A hidden target cannot have measured clearance')
    if not visible.any():
        return {'source': plane['source'], 'samples': 0}
    active = xyz[visible]
    normal = np.asarray(plane['normal'], float)
    scale = np.linalg.norm(normal)
    local = Rotation.from_quat(active[:,3:]).inv().apply(normal/scale)
    radii = np.abs(local)*np.array(obj['size_cm'])*.5
    radius = radii.sum(axis=1) if obj['shape']=='box' else np.hypot(radii[:,0], radii[:,1])+radii[:,2]
    expected = (active[:,:3]@normal-plane['offset_cm'])/scale-radius
    actual = np.array([float(row['support_clearance_cm']) for row in rows if row['visible']=='1'])
    require(np.max(abs(actual-expected)) < 1e-5, 'Support-plane distance is inconsistent with engine pose')
    return dict(source=plane['source'], samples=len(actual), min_mm=float(actual.min()*10),
                max_mm=float(actual.max()*10), below_by_over_1mm=int(np.sum(actual < -.1)))


def check(out):
    out = Path(out)
    require((out/'exit.json').is_file(), 'Wait for the engine to exit before inspecting a run')
    info = json.loads((out/'input.json').read_text('utf-8'))
    require(info['mode'] in ('replay', 'controller'), 'Not an offscreen recording')
    data, names, poses, risks, signature = inspect(Path(info['clip']))
    require(info['sha256'] == signature, 'Original input hashes changed')
    require(names == (out/'bones.txt').read_text('utf-8-sig').splitlines(), 'Bone order changed')
    rows, cams = read_csv(out/'runtime.csv'), read_csv(out/'frames.csv')
    n = len(rows)
    require(n == len(cams) and n > 0, 'Missing frame readbacks')
    log = (out/'Render.log').read_text('utf-8', errors='replace')
    require('INTERACTION READY ' in log and f'INTERACTION DONE frames={n} ' in log and ': Error:' not in log,
            'Incomplete UE session')
    field = lambda key, seq=rows, dtype=float: np.array([r[key] for r in seq], dtype=dtype)
    frame, src = field('frame', dtype=int), field('source_frame', dtype=int)
    require(np.array_equal(frame, np.arange(n)) and np.array_equal(frame, field('frame', cams)), 'Frame order')
    require(src.min() >= 0 and src.max() < data['frames'], 'Source frame range')
    require(np.max(abs(field('clock_s')-frame/data['fps'])) < 1e-7 and
            np.max(abs(field('source_s')-src/data['fps'])) < 1e-7, 'Clock drift')
    if info['mode'] == 'replay':
        require(np.array_equal(src, np.arange(data['frames'])) and all(r['mode']=='REPLAY' for r in rows),
                'Original clock not preserved')
        tested = None
    else:
        tested = controls(data, rows, src)
    obj = data['object']
    require([r['owner'] for r in rows] == [obj['owner'][f] or '-' for f in src], 'Ownership mismatch')
    require(np.array_equal(field('visible'), np.array(obj['visible'])[src]), 'Prop visibility mismatch')
    require(np.array_equal(field('gate'), np.isin(src, data['controls']['wait_frames'])), 'Gate mask')
    require(np.allclose(field('risk'), risks[src], atol=1e-6), 'AHP quality channel changed')
    live = np.zeros((n,len(names)), bool)
    for side in ('L','R'):
        mask = np.array(data['hands'][side])[src]
        require(np.array_equal(field(side), mask), f'Hand visibility mismatch ({side})')
        live[:, [name.endswith('_'+side) for name in names]] = mask[:, None]
    bones = np.fromfile(out/'UE-pose.bin', dtype=[('id','<i4'),('tr','<f4',(len(names),7))])
    require(np.array_equal(bones['id'],frame) and np.isfinite(bones['tr']).all(), 'UE bone data invalid')
    fk = global_bones(poses,names)
    hand_error = errors(bones['tr'].astype(float), fk[src], live)
    xyz = np.column_stack([field(k) for k in ('x','y','z','qx','qy','qz','qw')])
    prop_error = errors(xyz, np.array(obj['pose'])[src], np.ones(n, bool))
    support = support_check(data.get('support'), obj, xyz, rows)
    w,h = int(cams[0]['width']),int(cams[0]['height'])
    require((field('width',cams)==w).all() and (field('height',cams)==h).all(), 'Viewport changed')
    require(np.min(field('lit',cams)) > 0 and np.max(field('camera_error_cm',cams)) < .001 and
            np.max(field('rotation_error_deg',cams)) < .001, 'Camera readback mismatch')
    require(np.max(abs(field('fx',cams)-field('fy',cams))) < .01, 'Non-square pixel projection')
    mats = np.column_stack([field(f'm{i}{j}',cams) for i in range(4) for j in range(4)]).reshape(n,4,4)
    require(np.isfinite(mats).all(), 'Invalid projection')
    corners = (np.indices((2,2,2)).reshape(3,-1).T-.5)*np.array(obj['size_cm'])
    points = np.concatenate((bones['tr'][:,:,:3], np.einsum('nij,kj->nki', Rotation.from_quat(xyz[:,3:]).as_matrix(),
                                                           corners)+xyz[:,None,:3]), axis=1)
    masks = np.concatenate((live, np.repeat(field('visible')[:, None].astype(bool), 8, axis=1)), axis=1)
    screen = np.einsum('nki,nij->nkj', np.concatenate((points,np.ones((*points.shape[:2],1))),axis=2), mats)
    active = screen[masks]
    clipped = int(np.sum((active[:,3] <= 0) | (np.abs(active[:,:2]) > active[:,3:4]).any(axis=1)))
    mae = media(out, n, data['fps'], (w,h))
    files = ['UE.mp4','runtime.csv','UE-pose.bin','frames.csv','bones.txt','Render.log','input.json','exit.json']
    evidence = dict(mode=info['mode'], status=data['status'], diagnostic=data['status']=='partial',
                frames=n, source_frames=data['frames'], fps=data['fps'], viewport=[w,h],
                dll_sha256=info['engine']['dll_sha256'], inputs=signature, visible_bones=hand_error,
                prop=prop_error, controlled=tested, clipped_bone_or_corner_projections=clipped,
                effective_hfov=[float(field('hfov',cams).min()),float(field('hfov',cams).max())],
                peak_rgb_mae=mae, sha256={file:digest(out/file) for file in files})
    if 'support_source' in rows[0]:
        evidence['support'] = support
    if 'appearance' in info:
        mesh = info['appearance']
        require(digest(out/'display.flm') == mesh['display_sha256'], 'Display stream changed')
        require(digest(Path(mesh['path'])) == mesh['sha256'], 'Original OBJ changed')
        require(f'INTERACTION APPEARANCE vertices={mesh["vertices"]} triangles={mesh["triangles"]} proxy_only=1' in log,
                'Imported OBJ not acknowledged by UE')
        evidence['appearance'] = mesh
    return evidence


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('out', type=Path)
    directory = cli.parse_args().out
    proof = check(directory)
    if (directory/'verified.json').is_file():
        require(proof == json.loads((directory/'verified.json').read_text('utf-8')), 'Verification evidence changed')
    print(json.dumps(proof, indent=2))
