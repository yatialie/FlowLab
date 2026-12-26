"""Translate a real AHP1 stream, optionally with an S2 prop track, into Blender channels."""
import argparse
import csv
import json
import os
import struct
import subprocess
from model import Path, R, ahp, np, PLANE
from inspect_grip import digest, unpack


def wxyz(matrices):
    q = R.from_matrix(matrices.reshape(-1, 3, 3)).as_quat().reshape(*matrices.shape[:-2], 4)
    q[1:] *= np.cumprod(np.where((q[1:]*q[:-1]).sum(-1) < 0., -1., 1.), axis=0)[..., None]
    return q[..., [3, 0, 1, 2]]


def convert(path, dest, scale=0., origin=(0., 0., 0.)):
    p, q, fps, error = unpack(path)
    if error > .01:
        raise ValueError("Different skeleton rest offsets")
    n = len(p)
    with path.open("rb") as stream:
        fov = struct.unpack("<4siiiffff", stream.read(32))[5]
    meta = dict(file=path.name, inputSHA256=digest(path), scale=scale, origin=origin)
    cup = np.zeros((n, 3))
    rotation = np.tile(np.eye(3), (n, 1, 1))
    phases = np.full(n, -1)
    if scale:
        motion = path.parent/"S2Motion.csv"
        with motion.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if [int(r["frame"]) for r in rows] != list(range(n)):
            raise ValueError("Prop and hand clocks differ")
        delta = np.array([[float(row[k]) for k in ("dx","dy","dz","qx","qy","qz","qw")] for row in rows])
        phases = np.array([int(r["phase"]) for r in rows])
        world = R.from_quat(delta[:, 3:]).as_matrix()
        # Every prop delta is independent of its target placement. Source AHP is
        # in the local prop frame, the first-person game composes this same pair.
        p = (world[:, None] @ p[..., None])[..., 0] + delta[:, None, :3] + origin
        q = world[:, None] @ q
        cup = (delta[:, :3] + origin) @ PLANE
        rotation = PLANE @ world @ PLANE
        meta.update(motionSHA256=digest(motion), evidenceSHA256=digest(path.parent/(("Small" if scale < 1. else "Normal")+"_evidence.csv")))
    pos, rot = p @ PLANE, PLANE @ q
    local = rot.copy()
    translation = np.zeros_like(pos)
    for i, j in enumerate(ahp.par):
        if j < 0:
            translation[:, i] = pos[:, i] - ahp.rest[i]
        else:
            local[:, i] = rot[:, j].transpose(0,2,1) @ rot[:, i]
    np.savez_compressed(dest, pos=pos, rot=rot, fps=fps, loc=translation, curves=wxyz(local),
                        prop=cup, prop_rot=rotation, prop_q=wxyz(rotation), phase=phases, scale=scale,
                        fov=fov, names=ahp.names, lineage=json.dumps(meta))
    return meta


def make(source, target, blender, raw_only=False, controls=False):
    source, target = source.resolve(), target.resolve()
    target.mkdir(parents=True, exist_ok=False)
    cases = [("Original", source if raw_only else source/"Unadjusted.ahp", 0., (0., 0., 0.))]
    if controls:
        cases = [("SmallOnly", source/"S2A_Small.ahp", .8, (0., 0., 0.)),
                 ("OffsetOnly", source/"S2A_Normal.ahp", 1., (3.5, 5., 0.))]
    elif not raw_only:
        cases += [("Normal", source/"S2A_Normal.ahp", 1., (0., 0., 0.)),
                  ("Small", source/"S2A_Small.ahp", .8, (3.5, 5., 0.))]
    manifest = {}
    for stem, clip, scale, base in cases:
        manifest[stem] = convert(clip, target/(stem+".npz"), scale, base)
    cmd = [str(blender), "--background", "--factory-startup", "--disable-autoexec", "-t", "3",
           "--python-exit-code", "1", "--python", str(Path(__file__).with_name("bake_blender.py")),
           "--", str(target), *manifest.keys()]
    with (target/"build.log").open("xb") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
    for name in manifest:
        manifest[name].update(blendSHA256=digest(target/(name+".blend")),
                              replay=json.loads((target/(name+".json")).read_text()))
    (target/"manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--raw-only", action="store_true")
    group.add_argument("--controls", action="store_true",
                       help="Export separate size-only and offset-only variants.")
    parser.add_argument("--blender", default=Path(os.environ["LOCALAPPDATA"])/
                        "BlenderPortable/blender-4.5.17-windows-x64/blender.exe", type=Path)
    args = parser.parse_args()
    make(args.source, args.target, args.blender, args.raw_only, args.controls)
