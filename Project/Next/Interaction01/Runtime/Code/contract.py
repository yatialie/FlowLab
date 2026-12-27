"""Strict CPU check of the two runtime inputs. No video, source game or annotations are used."""
from pathlib import Path
import json
import math
import struct

import numpy as np

from stage import LAB, digest


def require(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f'Duplicate key {key}')
        obj[key] = value
    return obj


def vector(row, count):
    return (isinstance(row, list) and len(row) == count and
            all(type(x) in (int, float) and math.isfinite(x) for x in row))


def inspect(path):
    path = Path(path).resolve(strict=True)
    data = json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)
    require(type(data['version']) is int and data['version'] == 1, 'Unsupported version')
    reasons = data.get('reasons', [])
    require(isinstance(reasons, list) and all(isinstance(r, str) for r in reasons), 'Invalid reasons')
    require(data['status'] in ('ok', 'partial'), f'{data["status"]}: {" | ".join(reasons)}')
    n, fps = data['frames'], data['fps']
    require(type(n) is int and n > 0, 'Invalid frame count')
    require(type(fps) in (int, float) and 0 < fps <= 480, 'Invalid clock')
    rig, obj = data['rig'], data['object']
    require(rig['ahp'] == 'Performance.ahp' and rig['space'] == 'world', 'Only adjacent world-space Performance.ahp')
    ahp = path.with_name(rig['ahp'])
    require(ahp.resolve(strict=True) == ahp, 'Unexpected AHP redirect')
    require(obj['shape'] in ('box', 'cylinder'), 'Unsupported shape')
    require(vector(obj['size_cm'], 3) and min(obj['size_cm']) > 0, 'Target sizes must be positive')
    require(vector(obj['color'], 3) and all(x == int(x) and 0 <= x <= 255 for x in obj['color']), 'Invalid RGB')
    if 'support' in data:
        plane = data['support']
        require(isinstance(plane, dict) and plane.get('source') in ('provided', 'estimated'),
                'Support needs an evidence source')
        require(vector(plane.get('normal'), 3) and abs(math.dist(plane['normal'], [0,0,0])-1) <= .0001,
                'Support normal must have unit length')
        require(vector([plane.get('offset_cm')], 1), 'Invalid support offset')
    left, right = data['hands']['L'], data['hands']['R']
    for track in (left, right, obj['pose'], obj['visible'], obj['owner']):
        require(isinstance(track, list) and len(track) == n, 'Track length mismatch')
    for i, (l, r, pose, vis, owner) in enumerate(zip(left, right, obj['pose'], obj['visible'], obj['owner'])):
        require(all(type(x) is bool for x in (l, r, vis)), f'Invalid mask at F{i}')
        require(owner in (None, 'L', 'R', 'LR'), f'Unknown owner at F{i}')
        require(owner is None or (vis and ('L' not in owner or l) and ('R' not in owner or r)),
                f'F{i}: owner requires visible target and owning hand(s)')
        require(vector(pose, 7) and abs(sum(x*x for x in pose[3:])-1) <= .005, f'Invalid pose at F{i}')
    gates = data['controls']['wait_frames']
    require(isinstance(gates, list) and all(type(f) is int and 0 <= f < n for f in gates)
            and gates == sorted(set(gates)), 'Wait frames must be in order, unique and in range')
    raw = ahp.read_bytes()
    require(len(raw) >= 32, 'Truncated AHP')
    magic, version, count, bones, hz, *_ = struct.unpack_from('<4s3i4f', raw)
    require((magic, version, count, bones) == (b'AHP1', 1, n, 66), 'AHP header mismatch')
    require(math.isclose(fps, hz, rel_tol=1e-6, abs_tol=1e-5), 'AHP clock mismatch')
    offset = 32*(bones+1)
    require(len(raw) == offset+n*(4+28*bones), 'AHP byte count mismatch')
    names = [raw[32*i:32*(i+1)].split(b'\x00')[0].decode('ascii') for i in range(1, bones+1)]
    canonical = json.loads((LAB / 'Hands/AutoHands8/Assets/bones.json').read_text('utf-8-sig'))
    require(sorted(names) == sorted(canonical), 'Bone set does not match the installed Contour8 profile')
    packed = np.frombuffer(raw, '<f4', offset=offset).reshape(n, -1)
    require(np.isfinite(packed).all(), 'AHP contains invalid values')
    poses = packed[:, 1:].reshape(n, bones, 7)
    require(np.abs(np.sum(poses[:, :, 3:].astype(float)**2, axis=-1)-1).max() <= .005, 'AHP nonunit quaternion')
    return data, names, poses, packed[:, 0], {path.name: digest(path), ahp.name: digest(ahp)}


def global_bones(local, names):
    """Independent FK in UE cm and XYZW for the target hand profile; input order is arbitrary."""
    from scipy.spatial.transform import Rotation
    result = np.zeros_like(local, dtype=np.float64)
    done = set()

    def fill(name):
        if name in done:
            return
        i = names.index(name)
        bone, side = name.removeprefix('arc_').rsplit('_', 1)
        if bone == 'forearm':
            parent = None
        elif bone == 'wrist':
            parent = 'forearm'
        elif bone.endswith('01'):
            parent = 'wrist'
        else:
            parent = bone[:-1]+str(int(bone[-1])-1)
        rotation = Rotation.from_quat(local[:, i, 3:])
        position = local[:, i, :3]
        if parent:
            p = parent+'_'+side
            fill(p)
            j = names.index(p)
            up = Rotation.from_quat(result[:, j, 3:])
            position = up.apply(position)+result[:, j, :3]
            rotation = up*rotation
        result[:, i, :3] = position
        result[:, i, 3:] = rotation.as_quat()
        done.add(name)

    for bone in names:
        fill(bone)
    return result
