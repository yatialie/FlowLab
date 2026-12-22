"""Image consistency against a separate detector. No independent 3D ground truth exists."""

from pathlib import Path
import numpy as np
import json

P = Path(__file__).resolve().parents[1] / "Runs"
PALM = [0, 5, 9, 13, 17]
TIPS = [4, 8, 12, 16, 20]


def openz(s):
    return dict(np.load(P / (s + ".npz"), allow_pickle=False))


def center(x):
    return x[:, :, PALM].mean(2, keepdims=True)


def norm(x):
    return np.linalg.norm(x, axis=-1)


def rot(x, R):
    return np.einsum("n...j,nij->n...i", x, R)


def project(x, K):
    q = rot(x, K)
    return q[..., :2] / q[..., 2:].clip(1)


def ref(view):
    src = openz("ref/" + view)
    rows = src["raw"]
    w, h = src["size"]
    uv = rows[:, 3:].reshape(-1, 21, 2)
    radius = np.sqrt((norm(uv[:, PALM] - uv[:, PALM].mean(1, keepdims=True)) ** 2).mean(1))
    sel = (
        (rows[:, 2] >= 0.8)
        & (radius > w * (0.03 if view == "A" else 0.015))
        & ((uv > 0) & (uv < [w, h])).all((1, 2))
    )
    index = np.flatnonzero(sel)
    ref = np.full((int(src["frames"]), 2, 21, 2), np.nan)
    for i in index[np.argsort(radius[index])]:
        ref[int(rows[i, 0]), int(rows[i, 1])] = uv[i]
    return ref


def evaluate():
    data = openz("A/data")
    aux = openz("B/data")
    a = openz("mono")
    f = openz("fusion")
    raw = openz("old")
    b = openz("B/fit")
    s = openz("mapping")
    j = s["aux_id"]
    meta = json.loads((P / "analysis.json").read_text())
    K = aux["K"][j].copy()
    K[:, 0, 0] = K[:, 1, 1] = meta["geo"]["focal"]

    def to_b(x):
        return rot(x - s["center"][:, None, None], s["rot"])

    # Common root for shape comparison. All candidates use exactly the same camera matrices.
    local = b["xyz"][j]
    alt = rot(local - center(local), s["rot"].transpose(0, 2, 1)) + center(a["camera"])
    z = [a["camera"], alt, f["camera"]]
    ras = [project(x, data["K"]) for x in z]
    rbs = [project(to_b(x), K) + s["drift_px"][:, None, None] for x in z]
    ga = ref("A")
    gb = ref("B")[j]
    shared = a["valid"] & b["valid"][j] & s["common"][:, None]
    valid = shared & np.isfinite(ga[:, :, 0, 0]) & np.isfinite(gb[:, :, 0, 0])
    report = {"pairedReferenceHands": int(valid.sum()), "perCamera": {}}
    print("independent common hand frames", valid.sum(0))
    allerrors = []
    for name, pred, g, w in [("A", ras, ga, data["width"]), ("B", rbs, gb, aux["width"])]:
        diff = np.stack(
            [norm((x - center(x))[:, :, TIPS] - (g - center(g))[:, :, TIPS]) for x in pred], axis=2
        )
        full = np.stack([norm(x[:, :, TIPS] - g[:, :, TIPS]) for x in pred], axis=2)
        mask = shared & np.isfinite(g[:, :, 0, 0])
        outside = s["resumed"] & np.isfinite(g[:, :, 0, 0])
        print(
            name,
            "all available",
            int(mask.sum()),
            "centered mean px",
            diff[mask].mean((0, 2)).round(3),
            "common",
            diff[valid].mean((0, 2)).round(3),
            "absolute",
            full[valid].mean((0, 2)).round(3),
        )
        print(name, "resumed", outside.sum(), np.median(full[outside, 2]), "px")
        allerrors.append(diff / w * 100)
        report["perCamera"][name] = dict(
            available=int(mask.sum()),
            meanPx=diff[mask].mean((0, 2)).tolist(),
            commonPx=diff[valid].mean((0, 2)).tolist(),
            rawPixel=full[valid].mean((0, 2)).tolist(),
        )
    cost = (allerrors[0] + allerrors[1]) * 0.5
    for k, mask in [
        ("all", valid),
        ("adjusted", valid & s["adjusted"]),
        ("left", valid & (np.arange(2) == 0)),
        ("right", valid & (np.arange(2) == 1)),
    ]:
        if not mask.any():
            continue
        v = cost[mask]
        avg = v.mean((0, 2))
        delta = v[:, 2].mean(1) - v[:, 0].mean(1)
        info = dict(
            handFrames=len(v),
            mean=avg.tolist(),
            median=np.median(v, axis=(0, 2)).tolist(),
            p90=np.percentile(v, 90, axis=(0, 2)).tolist(),
            relativeChange=float(100 * (avg[2] / avg[0] - 1)),
            better=int((delta < -1.0e-6).sum()),
            worse=int((delta > 1.0e-6).sum()),
        )
        print(
            k,
            len(v),
            avg.round(4),
            "delta %",
            round(info["relativeChange"], 3),
            info["better"],
            info["worse"],
        )
        report[k] = info
    d = cost[:, :, 2].mean(-1) - cost[:, :, 0].mean(-1)
    idx = np.argsort(np.where(valid, d, -np.inf).ravel())
    report["worst"] = [
        dict(frame=int(i // 2), side="LR"[i % 2], delta=float(d.ravel()[i])) for i in idx[-5:][::-1]
    ]
    near = np.isfinite(ga[:, :, 0, 0])
    for k, z in [("UI04", raw), ("near", a), ("dual", f)]:
        pred = project(z["camera"], data["K"])
        ok = near & z["valid"]
        # Joint identities agree only if the palm lies on the same foreground hand.
        align = norm(center(pred) - center(ga))[..., 0] < 0.08 * data["width"]
        report[k] = {
            "valid": z["valid"].sum(0).tolist(),
            "detected": int(near.sum()),
            "match": int((ok & align).sum()),
            "bad": int((ok & ~align).sum()),
            "missing": int((near & ~ok).sum()),
        }
        print(k, report[k])
    (P / "assessment.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    evaluate()
