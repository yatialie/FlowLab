"""Read only local OBJ geometry and emit a normalized triangle stream for display."""
import ctypes
import hashlib
import math
import os
from pathlib import Path
import re
import struct

import numpy as np

from contract import require

MAX_BYTES = 12 * 1024 * 1024
MAX_POINTS = 80000
MAX_TRIANGLES = 120000
MAX_SIDES = 32
INTEGER = re.compile(r'[+-]?[0-9]{1,9}\Z')


def local_obj(argument):
    path = Path(argument).absolute()
    require(path.suffix.lower() == '.obj', 'Expected a local .obj')
    if os.name == 'nt':
        require(len(path.drive) == 2 and path.drive[1] == ':' and ':' not in str(path)[2:],
                'Only a local drive is accepted')
        kind = ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(path.anchor))
        require(kind in (2, 3, 6), 'Use a local drive')
        for part in [*reversed(path.parents), path]:
            require(not part.lstat().st_file_attributes & 0x400, 'Reparse points are not supported')
    require(path.is_file() and path.resolve() == path, 'Expected a regular local OBJ file')
    with path.open('rb') as handle:
        raw = handle.read(MAX_BYTES+1)
    require(0 < len(raw) <= MAX_BYTES and b'\0' not in raw, 'Empty, binary or oversized OBJ')
    return path, raw


def triangles(face, positions):
    """Clip ears after projection on the dominant plane. Refuse non-simple or non-planar n-gons."""
    if len(face) == 3:
        return [face]
    points = np.asarray([positions[k] for k in face], float)
    points -= points[0]
    scale = np.ptp(points, axis=0).max()
    require(scale > 0, 'Zero-area polygon')
    points /= scale
    normal = np.cross(points, np.roll(points,-1,axis=0)).sum(axis=0)
    length = np.linalg.norm(normal)
    require(length > 1e-12, 'Zero-area or crossed polygon')
    require(np.max(np.abs(points@normal)) <= length*1e-4, 'Triangulate non-planar polygons before import')
    xy = np.delete(points, np.abs(normal).argmax(), axis=1).tolist()
    def cross(a,b,c):
        u,v,w = xy[a],xy[b],xy[c]
        return (v[0]-u[0])*(w[1]-u[1])-(v[1]-u[1])*(w[0]-u[0])
    indices = list(range(len(face)))
    edges = list(zip(indices, indices[1:]+[0]))
    for j, (a,b) in enumerate(edges):
        for c,d in edges[j+1:]:
            if len({a,b,c,d}) == 4:
                if any(max(xy[a][axis], xy[b][axis]) < min(xy[c][axis], xy[d][axis]) or
                       max(xy[c][axis], xy[d][axis]) < min(xy[a][axis], xy[b][axis]) for axis in (0,1)):
                    continue
                require(cross(a,b,c)*cross(a,b,d) > 0 or cross(c,d,a)*cross(c,d,b) > 0,
                        'Polygon crosses itself; supply triangles')
    sign = 1 if sum(cross(0,b,c) for b,c in edges) > 0 else -1
    result = []
    while len(indices) > 3:
        for i,b in enumerate(indices):
            a, c = indices[i-1], indices[(i+1)%len(indices)]
            if sign*cross(a,b,c) <= 1e-12:
                continue
            if any(min(sign*cross(a,b,k),sign*cross(b,c,k),sign*cross(c,a,k)) >= -1e-12
                   for k in indices if k not in (a,b,c)):
                continue
            result.append([face[a],face[b],face[c]])
            indices.pop(i)
            break
        else:
            raise ValueError('Invalid polygon; supply simple planar faces')
    result.append([face[i] for i in indices])
    return result


def parse(raw):
    require(len(raw) <= MAX_BYTES and raw.count(b'\n') <= 360000, 'Too many records')
    positions, faces = [], []
    for number, line in enumerate(raw.decode('utf-8-sig').splitlines(), 1):
        require(len(line) <= 4096, f'Oversized line {number}')
        fields = line.partition('#')[0].split()
        if not fields:
            continue
        op, args = fields[0], fields[1:]
        if op == 'v':
            require(len(positions) < MAX_POINTS and len(args) in (3,4), f'Invalid vertex at line {number}')
            p = [float(x) for x in args]
            require(all(math.isfinite(x) and abs(x) <= 1.e8 for x in p) and (len(p)==3 or p[-1]==1),
                    f'Non-Cartesian vertex at line {number}')
            positions.append(p[:3])
        elif op == 'f':
            require(3 <= len(args) <= MAX_SIDES and len(faces)+len(args)-2 <= MAX_TRIANGLES, 'Face limits exceeded')
            ids = []
            for token in args:
                parts = token.split('/')
                require(len(parts) <= 3 and INTEGER.fullmatch(parts[0]) and
                        all(not x or INTEGER.fullmatch(x) for x in parts[1:]), f'Invalid face at line {number}')
                index = int(parts[0])
                idx = index-1 if index>0 else len(positions)+index
                require(0 <= idx < len(positions) and idx not in ids, f'Invalid vertex reference at line {number}')
                ids.append(idx)
            faces.extend(triangles(ids, positions))
        elif op in ('vt','vn','o','g','s','mtllib','usemtl'):
            # Never open a material, texture, script, network path, or any secondary file.
            continue
        else:
            raise ValueError(f'Unsupported OBJ record at line {number}')
    require(len(faces) >= 4, 'Need at least four triangles')
    active, local = np.unique(np.asarray(faces,dtype=np.int32).reshape(-1),return_inverse=True)
    points = np.asarray(positions,dtype=np.float64)[active]
    extents = np.ptp(points,axis=0)
    require(len(points)>=4 and extents.min() > 1.e-9, 'A three-dimensional bounding box is required')
    normalized = ((points-points.min(axis=0))/extents-.5).astype('<f4')
    require(np.linalg.matrix_rank(normalized.astype(float)-normalized[0], tol=1e-6)==3, 'Flat OBJ')
    indices = local.reshape(-1,3).astype('<u4')
    a,b,c = normalized[indices].transpose(1,0,2)
    require((np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-12).all(), 'Degenerate triangle')
    blob = struct.pack('<4sII',b'FLM1',len(points),len(faces))+normalized.tobytes()+indices.tobytes()
    return blob, extents, len(points), len(faces)


def prepare(argument, size_cm):
    path, raw = local_obj(argument)
    blob, extents, points, count = parse(raw)
    scale = np.array(size_cm, dtype=float)/extents
    info = dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), vertices=points, triangles=count,
                display_sha256=hashlib.sha256(blob).hexdigest(), axes='local UE +X forward +Y right +Z up',
                original_extents=extents.tolist(), scale_to_cm=scale.tolist(), proxy_only=True,
                anisotropy=float(scale.max()/scale.min()), warning='AABB scaled for display; actual mesh contact not verified.')
    return info,blob
