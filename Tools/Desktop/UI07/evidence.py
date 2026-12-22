"""Find sustained, opposing fingertips. A close projection alone never authorizes contact."""

import numpy as np
import cv2
from UI06.registration import PALM, spread
from UI04.palm import unit, norm

TIPS = np.arange(4, 21, 4)


def runs(x):
    return np.flatnonzero(np.diff(np.r_[0, x, 0])).reshape(-1, 2)


def candidates(data, obs, other, link, res):
    times = data["time"]
    j = link["aux_id"]
    va = obs["uv"]
    vb = other["uv"][j]
    ok = res["valid"] & ~res["secondary"] & obs["obs"] & other["obs"][j]
    ok &= link["eligible"] | link["resumed"]
    ok &= (obs["q"] > 0.38) & (other["q"][j] > 0.38) & link["common"][:, None]
    xa = spread(va[:, :, PALM])
    xb = spread(vb[:, :, PALM])
    ok &= (xa > 14) & (xb > 10)
    p = res["camera"]
    # Digit numbers are anatomical indices. All opposing cross-hand pairs and thumb pinches
    # are evaluated with the same evidence rule; neighbouring parallel fingers stay free.
    chosen = []
    dt = np.median(np.diff(times))
    for h, k in [(0, 1), (0, 0), (1, 1)]:
        for u, v in np.ndindex(5, 5):
            if h == k and (u != 0 or v == 0):
                continue
            l, r = TIPS[u], TIPS[v]

            def compare(view, radius):
                x, y = view[:, h, l], view[:, k, r]
                d1 = unit(x - view[:, h, l - 1])
                d2 = unit(y - view[:, k, r - 1])
                return norm(x - y) / ((radius[:, h] + radius[:, k]) * 0.5).clip(1), (d1 * d2).sum(-1)

            da, oa = compare(va, xa)
            db, ob = compare(vb, xb)
            reach = norm(p[:, h, l] - p[:, k, r])
            valid = ok[:, h] & ok[:, k] & (reach < (9.0 if h != k else 4.8))
            valid &= ((oa + ob) * 0.5 < 0.72) & (np.maximum(da, db) < 0.72)
            vote = valid & (np.maximum(da, db) < 0.49) & (np.minimum(da, db) < 0.36)
            for i, e in runs(valid):
                if times[e - 1] - times[i] + dt < 0.105 or vote[i:e].sum() < max(2, 0.23 * (e - i)):
                    continue
                if np.max(np.diff(times[i:e]), initial=0.0) > 0.115:
                    continue
                for t in range(i, e):
                    chosen.append(
                        (
                            int(t),
                            h,
                            u,
                            k,
                            v,
                            float(da[t]),
                            float(db[t]),
                            float(xa[t, [h, k]].mean()),
                            float(xb[t, [h, k]].mean()),
                        )
                    )
    return sorted(chosen)


def silhouette(image, points, h, u, k, v, spread_px):
    """Check whether locally sampled colours form two separate finger outlines.
    Distances are measured between foreground pixels. No fixed skin tone."""
    a, b = points[h, TIPS[u]], points[k, TIPS[v]]
    pa, pb = points[h, TIPS[u] - 1], points[k, TIPS[v] - 1]
    r = float(spread_px * 0.30)
    axis = unit(unit(a - pa) - unit(b - pb))
    if r < 3 or norm(axis) < 0.8:
        return None
    mid = (a + b) / 2
    # Subpixel grid with the closing axis horizontal.
    xx, yy = np.meshgrid(np.arange(-45, 46), np.arange(-23, 24))
    xy = mid + r / 18 * (xx[..., None] * axis + yy[..., None] * np.array([-axis[1], axis[0]]))
    H, W = image.shape[:2]
    if (xy < 0).any() or (xy > [W - 1, H - 1]).any():
        return None
    patch = cv2.remap(image, xy.astype("f"), None, cv2.INTER_LINEAR)
    ycc = cv2.cvtColor(patch, cv2.COLOR_BGR2YCrCb).astype(float)

    def color_samples(q, p):
        x = q * 0.53 + p * 0.47
        x, y = np.rint(x).astype(int)
        d = max(2, round(0.23 * r))
        if not (d <= x < W - d and d <= y < H - d):
            return None
        m = cv2.cvtColor(image[y - d : y + d + 1, x - d : x + d + 1], cv2.COLOR_BGR2YCrCb)
        return np.median(m.reshape(-1, 3), 0)

    refs = [color_samples(a, pa), color_samples(b, pb)]
    if any(x is None for x in refs):
        return None
    dist = np.min([norm((ycc - z) / [82.0, 19.0, 17.0]) for z in refs], axis=0)
    mask = (dist < 1.12).astype("u1")
    if mask.mean() > 0.97 or mask.mean() < 0.09:
        return None
    n, parts, stats, centers = cv2.connectedComponentsWithStats(mask)
    if n < 2:
        return None

    def main(mask):
        score = np.bincount(parts[mask].ravel(), minlength=n)
        score[0] = 0
        return int(score.argmax()) if score.max() > 35 else 0

    l = main((xx < -12) & (xx > -37) & (abs(yy) < 18))
    rgt = main((xx > 12) & (xx < 37) & (abs(yy) < 18))
    if not l or not rgt:
        return None
    if l == rgt:
        return 0.0
    distance = cv2.distanceTransform((parts != l).astype("u1"), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    return float(max(0, distance[parts == rgt].min() - 1.0) * r / 18)


def read_gaps(video, target, uv, rows, side):
    if not rows:
        return {}
    table = {}
    for rid, row in enumerate(rows):
        table.setdefault(int(target[row[0]]), []).append(rid)
    cap = cv2.VideoCapture(str(video), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
    out = {}
    try:
        for frame in range(max(table) + 1):
            if not cap.grab():
                raise ValueError("无法读取指尖核对帧。")
            if frame not in table:
                continue
            ok, im = cap.retrieve()
            if not ok:
                raise ValueError("指尖核对解码失败。")
            for rid in table[frame]:
                row = rows[rid]
                out[rid] = silhouette(im, uv[frame], *row[1:5], row[7 + side])
    finally:
        cap.release()
    return out


def contacts(data, obs, aux, other, link, res):
    rows = candidates(data, obs, other, link, res)
    ga = read_gaps(data["video"], np.arange(len(data["time"])), obs["uv"], rows, 0)
    gb = read_gaps(aux["video"], link["aux_id"], other["uv"], rows, 1)
    events = []
    for rid, row in enumerate(rows):
        t, h, u, k, v, da, db, ra, rb = row
        values = [gap / r for gap, r in ((ga[rid], ra), (gb[rid], rb)) if gap is not None]
        if len(values) < 1:
            continue
        # A visible gap in either view vetoes forced closure. A short-range scaled
        # distance preserves close approaches even in the absence of contact.
        rel = max(values)
        if rel > 0.65:
            continue
        close = len(values) == 2 and rel < 0.048 and max(da, db) < 0.62
        gap = min(2.4, rel * 3.45)
        if not close and rel < 0.048:
            gap = np.clip(0.90 * (max(da, db) - 0.17), 0.12, 0.58)
        events.append(
            dict(
                t=t,
                h=h,
                u=u,
                k=k,
                v=v,
                gap=float(0 if close else gap),
                closed=bool(close),
                a=ga[rid],
                b=gb[rid],
                score=max(da, db) + rel,
            )
        )
    # One fingertip can serve at most one physical contact at a time.
    claimed = set()
    selected = []
    for q in sorted(events, key=lambda e: e["score"]):
        keys = {(q["t"], q["h"], q["u"]), (q["t"], q["k"], q["v"])}
        if keys & claimed:
            continue
        claimed.update(keys)
        selected.append(q)
    grouped = {}
    for e in sorted(selected, key=lambda e: e["t"]):
        grouped.setdefault((e["h"], e["u"], e["k"], e["v"]), []).append(e)
    result = []
    for group in grouped.values():
        ids = np.array([e["t"] for e in group])
        for part in np.split(np.arange(len(ids)), np.where(np.diff(ids) > 1)[0] + 1):
            if len(part) < 3:
                continue
            for j in part:
                e = group[j]
                result.append(e)
    return sorted(result, key=lambda e: e["t"])
