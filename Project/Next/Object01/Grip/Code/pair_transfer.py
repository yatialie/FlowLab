"""Pair-derived target cup motion. No original game poses or labelled contacts."""
import argparse
import csv
import json
import shutil
from transfer import Path, np, digest, driver, run, gaussian_filter1d


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1,2)


def single(job, side):
    path, = job.glob("UserRuns/Near-*/Export/Performance.ahp")
    events = json.loads((job/"events.json").read_text(encoding="utf8"))
    if (digest(path) != events["summary"]["Performance.ahp"]
            or digest(path.with_name("Hands.npz")) != side["Hands.npz"]
            or digest(job/"input.mp4") != side["input.mp4"]):
        raise ValueError("Wrong observation stream")
    return path, events["frames"]


def positions(d, rows):
    xyz = np.array([[float(row["object_"+axis+"_cm"] or "nan")
                     for axis in "xyz"] for row in rows])
    hold = d["phase"] == 2
    good = np.isfinite(xyz).all(1) & hold
    usable = good.copy()
    for a,b in runs(~good):
        if a>0 and b<len(good) and hold[a:b].all() and b-a <= d["fps"]*.10:
            xyz[a:b] = np.linspace(xyz[a-1],xyz[b],b-a+2)[1:-1]
            usable[a:b] = True
    d["cup"][:] = 0.
    d["quat"][:] = [0.,0.,0.,1.]
    d["source_motion"][:] = "stationary"
    extents = []
    # Camera calibration gives a world up vector, but the alternate target scene
    # has an independent forward axis. Map the largest planar excursion toward
    # the camera (-X), preserve lateral direction, fit the unobstructed desk.
    for a,b in runs(usable):
        p = gaussian_filter1d(xyz[a:b], .9, axis=0, mode="nearest")
        p -= p[0].copy()
        radius = np.linalg.norm(p[:,:2], axis=1)
        k = np.argmax(radius)
        forward = p[k,:2] / radius[k] if radius[k] > .25 else np.array([1.,0.])
        basis = np.array([[-forward[0], -forward[1]], [forward[1], -forward[0]]])
        factor = min(1., 12./max(radius[k], .01))
        p[:,:2] = (p[:,:2] @ basis.T)*factor
        p[:,2] = np.clip(p[:,2], 0., 15.)
        if a:
            p += d["cup"][a-1]
        d["cup"][a:b] = p
        d["cup"][b:] = p[-1]
        d["source_motion"][a:b] = np.where(good[a:b], "pair_center", "short_gap_estimate")
        d["source_motion"][b:] = "missing_freeze"
        extents.append(dict(first=int(a),last=int(b-1),XYscale=float(factor),
                            horizontalBasis=basis.tolist(),maxObservedPlanarCm=float(radius[k])))
    return dict(sampled=int(good.sum()), shortGap=int((usable & ~good).sum()),
                missingInHold=int((hold & ~usable).sum()),mapping=extents)


def combine(a,b,observations,library,out):
    meta = json.loads((observations/"summary.json").read_text(encoding="utf8"))
    stream1, rows1 = single(a,meta["view_a"])
    stream2, rows2 = single(b,meta["view_b"])
    with (observations/"series.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != len(rows1) or len(rows) != len(rows2) or meta["side"] != "R":
        raise ValueError("Timebase or hand mismatch")
    union = []
    for i, (row,one,two) in enumerate(zip(rows, rows1,rows2)):
        if (int(row["frame"]) != i or int(row["direct_a"]) != int(one["observed"])
                or int(row["direct_b"]) != int(two["observed"])):
            raise ValueError("Joint evidence mismatch")
        use_a = bool(one["observed"])
        use_b = bool(two["observed"])
        usable = use_a or use_b
        union.append(dict(frame=i, time_s=float(row["time_s"]), phase=int(row["phase"]),
                          grip=float(row["grip"]), observed=usable, valid=usable,
                          a=use_a, b=use_b, inferred=bool(int(row["inferred"]))))
    cache = out.with_name(out.name+"-Inputs")
    cache.mkdir(exist_ok=False, parents=True)
    parts = []
    for label,clip in [("a",stream1),("b",stream2)]:
        # A branch cannot provide wrist/digit deltas when only B sees the hand.
        derived = [dict(row,valid=row[label],observed=row[label]) for row in union]
        path = cache/(label+".json")
        path.write_text(json.dumps(dict(frames=derived)),encoding="utf8")
        parts.append(driver(clip,path))
    inp = cache/"events.json"
    inp.write_text(json.dumps(dict(frames=union, source="paired estimates, direct hand union")),encoding="utf8")
    d = dict(fps=parts[0]["fps"])
    for field,dtype in [("valid",bool),("observed",bool),("phase",int),("grip",float)]:
        d[field] = np.asarray([r[field] for r in union],dtype=dtype)
    d["phase"][~d["valid"]] = -1
    d["grip"][~d["valid"]] = 0.
    d["raw_grip"] = d["grip"].copy()
    d["grip"][d["phase"]==2] = 1.
    for a0,b0 in runs(d["phase"] == 2):
        for i in range(a0-1,-1,-1):
            t = 1.-(a0-i)/(.24*d["fps"])
            if t<=0 or not d["valid"][i] or d["phase"][i] not in (0,1):
                break
            d["grip"][i] = max(d["grip"][i], t*t*(3.-2.*t))
    # Bone-angle residuals in the hand's own frame can be averaged. Wrist
    # translations and rotations come from the selected direct view only.
    count = np.maximum(1, parts[0]["valid"].astype(int)+parts[1]["valid"].astype(int))
    d["fingers"] = sum(v["fingers"]*v["valid"][:,None] for v in parts)/count[:,None]
    for field in ("wrist","rot"):
        d[field] = np.where(parts[0]["valid"][:,None], parts[0][field], parts[1][field])
    d["source_motion"] = parts[0]["source_motion"].copy()
    d["cup"],d["quat"] = parts[0]["cup"].copy(),parts[0]["quat"].copy()
    stats = positions(d,rows)
    details = dict(sourceB=str(stream2),sourceBHash=digest(stream2),
                   pairSource=str(observations), seriesHash=digest(observations/"series.csv"),
                   strength="hand-local angle averages from direct views; approach wrist from first available",
                   caveat="Paired visible-centre displacement only. Upright target. No lift or rotation truth.",
                   pairTrajectory=stats)
    run(stream1,inp,library,out,d,details)
    shutil.copyfile(stream2,out/"UnadjustedSecond.ahp")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("view1", "view2", "pair", "library", "out"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    combine(args.view1,args.view2,args.pair,args.library,args.out)
