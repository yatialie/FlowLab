"""Keep UI06 independent references, clocks, fingertip sample, views and visibility masks frozen."""

from inspect_take import P, D, np, os, sys, Path
import json
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(P.parent / "Code"))
from assess import openz, ref, rot, project, center, norm, TIPS


def evaluate(new, folder):
    data = openz("A/data")
    aux = openz("B/data")
    before = openz("fusion")
    raw = openz("mono")
    b = openz("B/fit")
    s = openz("mapping")
    j = s["aux_id"]
    meta = json.loads((P / "analysis.json").read_text())
    K = aux["K"][j].copy()
    K[:, 0, 0] = K[:, 1, 1] = meta["geo"]["focal"]
    oldrig = np.load(Path(os.environ["OLD_OUT"]) / "RigTargets.npz")["cm"]
    z = [before["camera"], new["camera"], oldrig, new["rig"]]
    ras = [project(x, data["K"]) for x in z]
    rbs = [
        project(rot(x - s["center"][:, None, None], s["rot"]), K) + s["drift_px"][:, None, None]
        for x in z[:2]
    ]
    ga = ref("A")
    gb = ref("B")[j]
    valid = (
        raw["valid"]
        & b["valid"][j]
        & s["common"][:, None]
        & np.isfinite(ga[:, :, 0, 0])
        & np.isfinite(gb[:, :, 0, 0])
    )
    report = {"pairedReferenceHands": int(valid.sum())}
    allerrors = []
    for name, pred, g, w in [("A", ras[:2], ga, data["width"]), ("B", rbs, gb, aux["width"])]:
        diff = np.stack(
            [norm((x - center(x))[:, :, TIPS] - (g - center(g))[:, :, TIPS]) for x in pred], axis=2
        )
        full = np.stack([norm(x[:, :, TIPS] - g[:, :, TIPS]) for x in pred], axis=2)
        allerrors.append(diff / w * 100)
        report[name] = dict(
            centered=diff[valid].mean((0, 2)).tolist(), rawPixel=full[valid].mean((0, 2)).tolist()
        )
    cost = (allerrors[0] + allerrors[1]) * 0.5
    for k, mask in [
        ("all", valid),
        ("left", valid & (np.arange(2) == 0)),
        ("right", valid & (np.arange(2) == 1)),
    ]:
        v = cost[mask]
        avg = v.mean((0, 2))
        delta = v[:, 1].mean(1) - v[:, 0].mean(1)
        info = dict(
            handFrames=len(v),
            mean=avg.tolist(),
            median=np.median(v, axis=(0, 2)).tolist(),
            p90=np.percentile(v, 90, axis=(0, 2)).tolist(),
            relativeChange=float(100 * (avg[1] / avg[0] - 1)),
            better=int((delta < -1.0e-5).sum()),
            worse=int((delta > 1.0e-5).sum()),
        )
        print(
            k,
            len(v),
            avg.round(4),
            "change %",
            round(info["relativeChange"], 3),
            info["better"],
            info["worse"],
        )
        report[k] = info
    report["fingers"] = cost[valid].mean(0).tolist()
    print("tips", cost[valid].mean(0).round(3))
    points = json.loads((P / "outline.json").read_text())
    samples = {}
    for name, projs, view in [("A", ras[:2], 0), ("B", rbs, 1), ("rigA", ras[2:], 0)]:
        errors = []
        for label, frames in points.items():
            k = int(label)
            for r, pairs in enumerate(frames):
                v, h = divmod(r, 2)
                if v != view or not before["valid"][k, h]:
                    continue
                g = np.array(pairs)
                g = (g + [160, 190]) * 2 if v == 0 else g + [320, 175]
                group = []
                for pp in projs:
                    err = norm(g[:, None] - pp[k, h, TIPS][None])
                    group.append(err[linear_sum_assignment(err)])
                errors.extend(np.stack(group, axis=1))
        samples[name] = dict(
            n=len(errors), meanPx=np.mean(errors, 0).tolist(), medianPx=np.median(errors, 0).tolist()
        )
        print(name, "manual", len(errors), np.mean(errors, 0).round(2))
    report["outline"] = samples
    score = np.stack([norm(x[:, :, TIPS] - ga[:, :, TIPS]) for x in ras[2:]], 2)
    mask = np.isfinite(ga[:, :, 0, 0]) & before["valid"]
    report["rigA"] = dict(
        n=int(mask.sum()),
        mean=score[mask].mean((0, 2)).tolist(),
        median=np.median(score[mask], axis=(0, 2)).tolist(),
        p90=np.percentile(score[mask], 90, axis=(0, 2)).tolist(),
    )
    print("UE rig absolute", report["rigA"])
    d = cost[:, :, 1].mean(-1) - cost[:, :, 0].mean(-1)
    idx = np.argsort(np.where(valid, d, -np.inf).ravel())
    report["worst"] = [
        dict(frame=int(i // 2), side="LR"[i % 2], delta=float(d.ravel()[i])) for i in idx[-5:][::-1]
    ]
    (folder / "scores.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        cap = dict(np.load(out / "Capture.npz"))
        cap.update(camera=cap["camera_m"] * 100, rig=np.load(out / "RigTargets.npz")["cm"])
        evaluate(cap, D)
    else:
        evaluate(dict(np.load(D / "trial.npz")), D)
