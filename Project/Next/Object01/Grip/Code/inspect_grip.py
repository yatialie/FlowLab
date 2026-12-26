"""Read actual AHP1 samples and bound skin/prop clearance in millimetres."""
import argparse
import csv
import hashlib
import json
import struct

from model import N, SEG, NAMES, WT, PLANE, Path, R, ahp, gap, np
import skincheck


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def unpack(path):
    data = path.read_bytes()
    magic, version, n, bones, fps, *_ = struct.unpack_from("<4siiiffff", data)
    if (magic, version, bones) != (b"AHP1", 1, 66) or n < 1 or fps <= 0:
        raise ValueError("Not a 66-bone Contour8 AHP1 clip")
    if any(struct.unpack_from("32s", data, 32*(i+1))[0].rstrip(b"\0").decode() != name
           for i, name in enumerate(ahp.names)):
        raise ValueError("Unexpected skeleton order")
    raw = np.frombuffer(data, "<f4", offset=32*(1+bones)).reshape(n, bones * 7 + 1)
    local = raw[:, 1:].reshape(n, bones, 7).astype(float)
    if not np.all(np.isfinite(local)):
        raise ValueError("Non-finite animation")
    offsets = local[:, :, :3] @ ahp.Y
    quaternion = local[:, :, 3:]
    if np.max(abs(np.linalg.norm(quaternion, axis=-1)-1.)) > 1.e-5:
        raise ValueError("Quaternion not normalized")
    q = R.from_quat(quaternion.reshape(-1, 4)).as_matrix().reshape(n, bones, 3, 3)
    q = ahp.Y @ q @ ahp.Y
    p = offsets.copy()
    order = [b + j for b in (0, 33) for j in [1, 0, *range(2, 33)]]
    stretch = 0.
    for i in order:
        parent = ahp.par[i]
        if parent < 0:
            continue
        delta = offsets[:, i] - (ahp.rest[i] - ahp.rest[parent])
        stretch = max(stretch, np.linalg.norm(delta, axis=1).max())
        p[:, i] = p[:, parent] + (q[:, parent] @ offsets[:, i, :, None])[..., 0]
        q[:, i] = q[:, parent] @ q[:, i]
    return p @ ahp.Y, ahp.Y @ q, fps, stretch * 10.


def inspect_surface(vertices, scale):
    # Relative to a right-hand grasp. Triangle-wise tangent planes certify
    # separation from the full cone, including material between vertices.
    surf = gap(vertices, scale)
    xyz = vertices[skincheck.F]
    centers = xyz[:, :, :2].mean(1)
    normals = centers / np.maximum(np.linalg.norm(centers, axis=1, keepdims=True), 1.e-8)
    projected = np.einsum("ijk,ik->ij", xyz[:, :, :2], normals)
    slope = .54 * scale / 10.6
    support = projected - (3.8 * scale + xyz[:, :, 2] * slope)
    z_min, z_max = xyz[:, :, 2].min(1), xyz[:, :, 2].max(1)
    extra = np.zeros_like(z_min)
    for z in (1.07, 1.35, 9.57):
        extra[(z_min <= z + .115) & (z_max >= z)] = .013 * scale
    # Circular lip and foot are contained in these two padded slabs.
    extra[z_min <= .19+.105*scale] = .055 * scale
    extra[z_max >= 10.6-.175*scale] = .055 * scale
    lower = (support.min(1) - extra) / np.hypot(1., slope)
    lower = np.maximum(lower, np.maximum(-z_max-.05, z_min-10.6-.175*scale))
    # Conservative AABB bounds of the whole handle sweep. Above zero suffices.
    bmin = np.array([-.55*scale, -8.15*scale, 5.6 - 3.47 - .55*scale])
    bmax = np.array([ .55*scale, -(4.1-3.5*np.sin(np.deg2rad(2.))-.55)*scale,
                     5.6 + 3.47 + .55*scale])
    dist = np.maximum(xyz.min(1) - bmax, bmin - xyz.max(1))
    handle = dist.max(1).min()
    return dict(skin_mm=surf[:N].min()*10., nail_mm=surf[N:].min()*10.,
                wall_bound_mm=lower.min()*10., handle_bound_mm=handle*10.,
                min_z_mm=z_min.min()*10.,
                **{key+"_mm": surf[:N][SEG[:N] == 4 + 3*j].min()*10.
                   for j, key in enumerate(NAMES)})


def surfaces(p, q, left, scale):
    valid = np.zeros((len(p), 2), dtype=bool)
    valid[:, int(left)] = True
    transforms = skincheck.mtx(p, q)
    contacts = skincheck.run(transforms, valid, threads=2)[:, :, 0].sum(1)
    start = 33 if left else 0
    for i, trans in enumerate(transforms):
        vertices = WT @ trans[start:start+33].transpose(0, 2, 1).reshape(-1, 3)
        if left:
            vertices = vertices @ PLANE
        yield dict(frame=i, self_triangles=int(contacts[i]), **inspect_surface(vertices, scale))


def section(rows):
    if not rows:
        return {}
    stats = dict(frames=len(rows), selfIntersectFrames=sum(r["self_triangles"] > 0 for r in rows))
    for key in ("skin_mm", "nail_mm", "wall_bound_mm", "handle_bound_mm", "min_z_mm"):
        worst = min(rows, key=lambda row:row[key])
        stats[key] = dict(min=float(worst[key]), frame=worst["frame"])
    stats["maxEnvelopeIntrusionMm"] = float(max(0., -min(r["skin_mm"] for r in rows)))
    stats["maxPossibleWallIntrusionMm"] = float(max(0., -min(r["wall_bound_mm"] for r in rows)))
    for key in NAMES:
        contacts = [r[key+"_mm"] for r in rows]
        stats[key] = dict(minMm=float(min(contacts)), maxMm=float(max(contacts)),
                          framesWithin1mm=sum(int(-1.e-5 <= d <= 1.) for d in contacts))
    return stats


def report(path, dest, left, scale, hold=None, available=None):
    p, q, fps, stretch = unpack(path)
    ok = np.ones(len(p), dtype=bool) if available is None else np.asarray(available, dtype=bool)
    if len(ok) != len(p):
        raise ValueError("Hand availability does not match the AHP clock")
    rows = []
    if ok.any():
        rows = list(surfaces(p[ok], q[ok], left, scale))
        for i, row in zip(np.flatnonzero(ok), rows):
            row["frame"] = int(i)
    if hold is None:
        hold = [len(p)-1]
    grip = set(hold)
    info = dict(file=path.name, sha256=digest(path), fps=fps, frames=len(p),
                missingFrames=int((~ok).sum()), validFrames=len(rows),
                left=left, radialScale=scale, maxRestTranslationErrorMm=float(stretch),
                all=section(rows), hold=section([r for r in rows if r["frame"] in grip]),
                transition=section([r for r in rows if r["frame"] not in grip]))
    dest.mkdir(exist_ok=True, parents=True)
    with (dest/(path.stem+".csv")).open("x", newline="", encoding="utf-8-sig") as stream:
        columns = list(rows[0]) if rows else ["frame"]
        writer = csv.DictWriter(stream, fieldnames=columns+["valid"])
        writer.writeheader()
        found = {r["frame"]: r for r in rows}
        for i in range(len(ok)):
            writer.writerow(dict(found.get(i, dict(frame=i)), valid=int(ok[i])))
    (dest/(path.stem+".json")).write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf8")
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for prefix, left in [("", False), ("L", True)]:
        for kind, scale in [("Normal", 1.), ("Small", .8)]:
            path = args.source/(prefix+kind+".ahp")
            info = report(path, args.output, left, scale)
            print(info["file"], info["maxRestTranslationErrorMm"], info["all"])
