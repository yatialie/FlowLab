"""Generate S2 animation layers. Only video-inferred hands and events enter this pass."""
import csv
import argparse
import json
import shutil

from model import Path, R, np, ahp, WT, gap, matrices, rig
from inspect_grip import digest, unpack, report, skincheck
from scipy.ndimage import gaussian_filter1d
from fit import export, animate

# The original AHP camera looks down -Y. The target sees the cup from -X,
# slightly above the table. Relative checks use only these target parameters.
FORWARD = np.array([45., 4., -29.5])
FORWARD /= np.linalg.norm(FORWARD)
RIGHT = np.cross([0., 0., 1.], FORWARD)
RIGHT /= np.linalg.norm(RIGHT)
VIEW = np.stack([RIGHT, -FORWARD, np.cross(FORWARD, RIGHT)], axis=1)
FIELDS = "frame time_s sensor_frame valid depth_state phase grip dx dy dz qx qy qz qw".split()


def csv_out(path, keys, rows):
    with path.open("x", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream)
        writer.writerow(keys)
        writer.writerows(rows)


def driver(source, events):
    """Use AHP wrist motion and local finger flexion. Keep unsupported frames marked."""
    p, q, fps, stretch = unpack(source)
    n = len(p)
    payload = json.loads(events.read_text(encoding="utf-8-sig"))
    rows = payload["frames"]
    summary = payload.get("summary", {})
    if summary.get("side", "R") != "R":
        raise ValueError("Expected right-hand events")
    if "Performance.ahp" in summary and summary["Performance.ahp"] != digest(source):
        raise ValueError("The event file belongs to another input")
    if len(rows) != n or not (np.isclose(fps, 30.) or np.isclose(fps, 60.)) or stretch > .05:
        raise ValueError("Mismatched clip, frame rate or bind pose")
    if [r["frame"] for r in rows] != list(range(n)):
        raise ValueError("Events must map one-to-one to video frames")
    if any(abs(float(row.get("time_s", i/fps)) - i/fps) > .001 for i,row in enumerate(rows)):
        raise ValueError("Clock mismatch")
    valid = np.array([bool(r["valid"]) for r in rows])
    observed = valid & np.array([bool(r["observed"]) for r in rows])
    phase = np.array([r["phase"] for r in rows], dtype=int)
    grip = np.array([r.get("grip") or 0 for r in rows], dtype=float)
    if not np.isin(phase, np.arange(-1, 5)).all() or not ((grip >= 0.) & (grip <= 1.)).all():
        raise ValueError("Invalid event stream")
    if np.any(valid & (np.linalg.norm(p[:, 0], axis=1) > 250.)):
        raise ValueError("Right-hand source marked valid but parked outside view")
    phase[~valid] = -1
    grip[phase < 0] = 0.
    grip[phase == 2] = 1.
    raw_grip = grip.copy()
    # Prepare the target grasp before a detected hold. Never change input
    # event labels, bridge a missing hand or turn a lost object into a release.
    for start in np.flatnonzero((phase == 2) & np.r_[True, phase[:-1] != 2]):
        for i in range(start-1, -1, -1):
            t = 1.-(start-i)/(.24*fps)
            if t <= 0. or not valid[i] or phase[i] not in (0, 1):
                break
            grip[i] = max(grip[i], t*t*(3.-2.*t))
    unconfirmed = False
    for i in range(n):
        if phase[i] >= 0:
            unconfirmed = phase[i] == 2
        elif unconfirmed and valid[i]:
            grip[i] = 1.
        else:
            unconfirmed = False
    # FK readback uses the fixed view already applied inside the animation.
    wrist = p[:, 0] @ VIEW.T
    angle = VIEW @ q[:, 0]
    parent = np.array(ahp.par[2:17])
    local = q[:, parent].swapaxes(-2, -1) @ q[:, 2:17]
    euler = R.from_matrix(local.reshape(-1, 3, 3)).as_euler("xyz", degrees=True).reshape(n, 5, 3, 3)
    # One flexion axis per knuckle plus spread, three-axis thumb base.
    fingers = np.c_[euler[:, :4, 0, 0], euler[:, :4, :, 2].reshape(n, 12),
                    euler[:, 4, 0], euler[:, 4, 1:, 2]]
    # Filter only within each uninterrupted run of usable observations.
    for lo, hi in np.flatnonzero(np.diff(np.r_[False, valid, False])).reshape(-1, 2):
        span = slice(lo, hi)
        wrist[span] = gaussian_filter1d(wrist[span], .9, axis=0, mode="nearest")
        fingers[span] = gaussian_filter1d(fingers[span], .8, axis=0, mode="nearest")
        smoothed = gaussian_filter1d(angle[span], 1., axis=0, mode="nearest")
        u, _, v = np.linalg.svd(smoothed)
        angle[span] = u @ v
    delta = np.zeros((n, 3))
    rot = np.zeros((n, 3))
    cup = np.zeros((n, 3))
    tilt = np.zeros((n, 3))
    # Anchor each continuous take in the target's coordinate system.
    available = np.flatnonzero(valid)
    locks = np.flatnonzero((phase == 2) & valid)
    source_motion = np.full(n, "stationary", dtype="<U28")
    if len(available):
        # No detection is allowed to imply a lift just by nearing a cup.
        anchor = locks[0] if len(locks) else available[np.argmax(grip[available])]
        reference = np.zeros(3)
        reference_tilt = np.zeros(3)
        active = False
        for i in range(n):
            if i:
                cup[i] = cup[i-1]
                tilt[i] = tilt[i-1]
            if not valid[i] or phase[i] == -1:
                source_motion[i] = "missing_freeze" if active else "unknown"
                active = False
            if not valid[i]:
                continue
            if phase[i] == 2 and not active:
                anchor = i
                reference = cup[i].copy()
                reference_tilt = tilt[i].copy()
            active = phase[i] == 2
            delta[i] = wrist[i] - wrist[anchor]
            rot[i] = R.from_matrix(angle[i] @ angle[anchor].T).as_rotvec()
            if phase[i] == 2:
                # Limit reach to the target working volume. No default lift.
                extent = np.array([14. if delta[i, 0] < 0 else 8., 9., 15.])
                cup[i] = reference + extent * np.tanh(delta[i] / extent)
                cup[i, 2] = max(0., cup[i, 2])
                tilt[i] = reference_tilt + np.tanh(rot[i]) * np.array([.17, .22, .3]) * min(cup[i, 2], 1.)
                source_motion[i] = "estimated_from_wrist"
    quat = R.from_rotvec(tilt).as_quat()
    return dict(fps=fps, phase=phase, grip=grip, observed=observed, valid=valid,
                wrist=delta, rot=rot, cup=cup, quat=quat, fingers=fingers,
                source_motion=source_motion, raw_grip=raw_grip)


def adapt(d, closed, scale):
    g = d["grip"]
    # Solve a path for the requested grip, leaving the source untouched.
    path = animate(closed, 101)
    base = np.stack([np.interp(g, np.linspace(0, 1, len(path)), values)
                     for values in path.T], axis=1)
    x = base.copy()
    usable = d["valid"]
    free = ((1.-g)*usable)[:, None]
    weight = free * np.where(d["observed"][:, None], .65, .33)
    # Wrist motion in free space, relative to the lock frame. Keep the palm
    # outside the cup while selecting an approach vector.
    w = d["wrist"]
    x[:, :3] += free * np.tanh(w / [13., 11., 7.]) * [13., 11., 3.]
    x[:, 3:6] += weight * np.tanh(d["rot"]) * [16., 16., 22.]
    limits = np.array([3., 3., 3., 3., *([17., 20., 12.]*4), 15., 14., 17., 13., 13.])
    angles = d["fingers"] - x[:, 6:]
    x[:, 6:] += weight * np.clip(angles, -limits, limits)
    # Shrink the additive term if it would put the hand through the prop.
    # Never stretch a finger; retain the effective weights as audit evidence.
    strength = np.ones(len(x))
    rejected = np.zeros(len(x), dtype=bool)
    for factor in (1., .75, .5, .25, .125, 0.):
        trial = base + (x-base) * strength[:, None]
        idx = np.flatnonzero(rejected) if factor != 1. else np.flatnonzero(free[:,0] > 0.)
        if not len(idx):
            break
        trial[idx] = base[idx] + (x[idx] - base[idx])*factor
        strength[idx] = factor
        if not factor:
            break
        model = rig(trial[idx])
        p, q, *_ = ahp.resolve(model)
        clash = skincheck.run(skincheck.mtx(p,q), model["valid"], threads=2)[:, :, 0].sum(1) > 0
        for i, m, hit in zip(idx, matrices(trial[idx]), clash):
            v = WT @ m
            rejected[i] = hit or gap(v, scale).min() < .016 or v[:, 2].min() < .25
    # Limit the additive amplitude around a rejection; do not impute
    # missing observations. Recheck the exact result when exporting.
    allowed = np.where(usable, strength, 0.)
    for run in (allowed, allowed[::-1]):
        for i in range(1, len(run)):
            run[i] = min(run[i], run[i-1] + 5. / d["fps"])
    return base + (x-base)*allowed[:,None], weight[:, 0]*allowed, allowed


def run(source, events, library, out, data=None, provenance=None):
    if data is None:
        data = driver(source, events)
    n = len(data["phase"])
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(source, out/"Unadjusted.ahp")
    csv_out(out/"S2Motion.csv", FIELDS, [
        (i, i/data["fps"], i, int(data["valid"][i]), 0, data["phase"][i], data["grip"][i],
         *data["cup"][i], *data["quat"][i]) for i in range(n)])
    info = dict(input=str(source), sourceHash=digest(source), eventFile=str(events),
                eventHash=digest(events), frames=n, fps=data["fps"], observed=int(data["observed"].sum()),
                inferred=int((data["valid"] & ~data["observed"]).sum()),
                missing=int((~data["valid"]).sum()), strength="capped delta from video, not truth",
                phases={str(i): int((data["phase"] == i).sum()) for i in range(-1, 5)},
                minCm=data["cup"].min(0).tolist(), maxCm=data["cup"].max(0).tolist(),
                controlledHold="constant model pose relative to the tapered cup",
                caveat="Wrist-following during estimated holds is a game rule, not a measured lift.",
                preShapeSeconds=.24,
                unknownFrozenGripFrames=int(((data["phase"]<0) & (data["grip"]>0)).sum()), sizes={})
    if provenance:
        info.update(provenance)
    for kind, scale in [("Normal", 1.), ("Small", .8)]:
        template = library/(kind+".npz")
        with np.load(template) as datafile:
            closed = datafile["params"][-1]
        x, blend, strength = adapt(data, closed, scale)
        outname = out/("S2A_"+kind+".ahp")
        export(x, outname, fps=data["fps"], available=data["valid"])
        csv_out(out/(kind+"_evidence.csv"),
                ["frame","hand_source","phase","input_grip","grip","video_joint_delta_weight",
                 "wrist_delta_weight","safety_factor","prop_motion"], [
                    (i, "observed" if data["observed"][i] else "inferred" if data["valid"][i] else "missing",
                     data["phase"][i], data["raw_grip"][i], data["grip"][i], blend[i],
                     (1.-data["grip"][i])*data["valid"][i]*strength[i], strength[i],
                     data["source_motion"][i]) for i in range(n)])
        info["sizes"][kind] = dict(templateHash=digest(template), sha256=digest(outname),
                                  videoFingerFrames=int((blend>0).sum()),
                                  maxJointDeltaWeight=float(blend.max()),
                                  attenuatedValidFrames=int(((strength < 1.) & data["valid"]).sum()))
    (out/"manifest.json").write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf8")
    print(json.dumps(info, indent=2))
    for kind, scale in [("Normal", 1.), ("Small", .8)]:
        audit = report(out/("S2A_"+kind+".ahp"), out/"Checks", False, scale,
                       np.flatnonzero(data["phase"]==2), data["valid"])
        print(kind, audit["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "events", "library", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run(args.source, args.events, args.library, args.output)
