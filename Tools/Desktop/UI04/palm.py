"""LiDAR surface sampling, Head03 R3 rigid translation, and subject continuity."""

import warnings
import numpy as np
from UI04.sensor import check

palms = [0, 5, 9, 13, 17]


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-6)


def norm(x):
    return np.linalg.norm(x, axis=-1)


def world(p, od):
    return np.einsum("n...j,nij->n...i", p, od["R"]) + od["center"].reshape(
        len(p), *([1] * (p.ndim - 2)), 3
    )


def palm(od, a, solution):
    d = {"z": od["depth"], "conf": od["conf"]}
    p = solution["xyz"].astype(float)
    n = len(p)
    ok = solution["valid"]
    t = od["time"]
    uv = a["uv"]
    w = float(od["width"])
    h = float(od["height"])
    center = uv[:, :, palms].mean(2)
    shape = p[:, :, palms].mean(2)
    # Sample inside the projected palm so that surfaces of the held item and tips do not attract every joint.
    q2 = uv[:, :, 5::4] * 0.63 + uv[:, :, :1] * 0.37
    q3 = p[:, :, 5::4] * 0.63 + p[:, :, :1] * 0.37
    q2 = np.concatenate((q2, center[:, :, None]), 2)
    q3 = np.concatenate((q3, shape[:, :, None]), 2)
    ix = ((q2 + 0.5) * [256 / w, 192 / h]).astype(int)
    x, y = (ix[..., None, :] + np.array([[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1]])).transpose(
        4, 0, 1, 2, 3
    )
    on = (x >= 0) & (x < 256) & (y >= 0) & (y < 192)
    key = np.arange(n)[:, None, None, None], y.clip(0, 191), x.clip(0, 255)
    z = d["z"][key] / 10
    confidence = d["conf"][key]
    keep = (confidence > 0) & (z > 18) & (z < 125) & on
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        rms = np.nanmedian(np.where(keep, z, np.nan), axis=-1)
        dev = np.nanmedian(np.where(keep, abs(z - rms[..., None]), np.nan), axis=-1)
        # A centimeter-scale surface-to-center allowance, fixed in advance for all recordings.
        delta = rms + 1.2 - q3[..., 2]
        good = (keep.sum(3) >= 3) & (dev < 1.1) & (abs(delta) < np.maximum(14, q3[..., 2] * 0.30))
        shift = np.nanmedian(np.where(good, delta, np.nan), axis=2)
        spread = np.nanmedian(np.where(good, abs(delta - shift[..., None]), np.nan), axis=2)
    count = good.sum(2)
    use = (count >= 3) & (spread < 1.25) & a["obs"] & (a["q"] > 0.20) & ok
    raw = np.where(use, shift, 0.0)
    smooth = np.zeros_like(raw)
    for side in (0, 1):
        for i in np.flatnonzero(use[:, side]):
            j = np.where((abs(t - t[i]) <= 0.065) & use[:, side])[0]
            j = j[abs(raw[j, side] - raw[i, side]) < 3.5]
            smooth[i, side] = np.average(
                raw[j, side], weights=np.exp(-0.5 * ((t[j] - t[i]) / 0.032) ** 2)
            )
    # Guard against sub-noise changes, limit medium confidence adjustments.
    weight = np.clip((count - 1) / 3, 0.4, 1.0) / (1 + (np.nan_to_num(spread) / 1.45) ** 2)
    dz = smooth * weight
    corrected = p + (shape / np.maximum(shape[..., 2:], 1.0))[:, :, None, :] * dz[..., None, None]
    assert np.max(abs((corrected - corrected[:, :, :1]) - (p - p[:, :, :1]))) < 1.0e-7
    return corrected, use


def spans(mask):
    return np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0])).reshape(-1, 2)


def correct(od, a, r):
    t = od["time"]
    p = r["xyz"].astype(float)
    v = r["valid"]
    first, use = palm(od, a, r)
    s = p[:, :, palms].mean(2)
    ray = s / np.maximum(s[..., 2:], 1.0)
    normal = unit(np.cross(p[:, :, 5] - p[:, :, 17], p[:, :, 9] - p[:, :, 0]))
    view = abs((normal * unit(s)).sum(2))
    extent = np.median(norm(p[:, :, 8::4] - p[:, :, :1]) / norm(p[:, :, 5::4] - p[:, :, :1]).clip(2), 2)
    delta = first[:, :, 0, 2] - p[:, :, 0, 2]
    # Reduce edge-on palms and avoid using a closed fist's finger surfaces as the palm.
    evidence = np.clip((view - 0.36) / 0.30, 0, 1) * np.clip((extent - 1.10) / 0.4, 0, 1) * use
    evidence *= 1 / (1 + (np.abs(delta) / 6.0) ** 4)
    # Short, timestamp-based offline filter. Window centers and cutoffs are common to all takes.
    out = np.zeros_like(delta)
    state = np.zeros_like(delta, dtype="u1")
    for h in (0, 1):
        for start, end in spans(v[:, h]):
            for i in range(start, end):
                sl = slice(max(start, i - 12), min(end, i + 13))
                dt = np.abs(t[sl] - t[i])
                wt = np.exp(-0.5 * (dt / 0.074) ** 2) * (dt < 0.18)
                q = evidence[sl, h]
                x = delta[sl, h]
                val = wt * q
                if val.sum() <= 1.0e-7:
                    continue
                # Robustly suppress isolated bad returns. Loss of confidence fades over real time.
                sort = np.argsort(x)
                ref = x[sort][np.searchsorted(np.cumsum(val[sort]), 0.5 * val.sum())]
                a = val / (1 + ((x - ref) / 1.8) ** 2)
                out[i, h] = np.average(x, weights=a) * min(1.0, (val.sum() / wt.sum()) / 0.72)
                if abs(out[i, h]) > 0.03:
                    state[i, h] = 2 if evidence[i, h] > 0.05 else 1
                else:
                    out[i, h] = 0.0
    adjusted = p + ray[:, :, None, :] * out[..., None, None]
    assert np.abs((p - p[:, :, :1]) - (adjusted - adjusted[:, :, :1])).max() < 1.0e-7
    return adjusted, state, out


def calibrate(od, a, fitted, options):
    """Gate sides independently. An interruption cannot silently switch to a different person."""
    t = od["time"]
    xyz, state, dz = correct(od, a, fitted)
    center = a["uv"][:, :, palms].mean(2)
    w, h = od["width"], od["height"]
    palm0 = fitted["xyz"][:, :, palms].mean(2)
    scene = world(palm0, od)
    eligible = (a["q"] > 0.32) & a["obs"] & fitted["valid"] & (palm0[..., 2] > 13) & (palm0[..., 2] < 95)
    eligible &= (center > [0.02 * w, 0.02 * h]).all(-1) & (center < [0.98 * w, 0.98 * h]).all(-1)
    check(eligible.any(), "未找到可靠的近景手。请让手掌中心完整入画。")
    side = options["hand"]
    if side == "auto":
        first = np.flatnonzero(eligible.any(1))[0]
        early = t <= t[first] + 1.5
        weight = eligible[early] * a["q"][early] / np.maximum(10, palm0[early, :, 2])
        selected = [int(np.argmax(weight.sum(0)))]
    else:
        selected = {"left": [0], "right": [1], "both": [0, 1]}[side]
    valid = np.zeros_like(eligible)
    stops = {}
    for arm in selected:
        ids = np.flatnonzero(eligible[:, arm])
        if not len(ids):
            continue
        end = len(t)
        for j, i in zip(ids[:-1], ids[1:]):
            dt = t[i] - t[j]
            if dt > 0.55 or norm(scene[i, arm] - scene[j, arm]) > min(20.0, max(11.0, 200 * dt)):
                end = int(j + 1)
                stops["LR"[arm]] = end
                break
        valid[:end, arm] = eligible[:end, arm]
    check(valid.any(), "所选手没有可靠输出。请检查左右手或改用自动选择主手。")
    check(np.isfinite(xyz[valid]).all(), "检测到无效的手部位置。")
    state[~valid] = 0
    # A nearby depth estimate cannot turn a missing measurement into a direct observation.
    state[(state == 2) & od["missing"][:, None]] = 1
    wp = world(xyz, od)
    motion = xyz
    if options["stabilize"]:
        motion = (wp - od["center"][0]) @ od["R"][0]
    return dict(camera=xyz, world=wp, pose=motion, valid=valid, depth_state=state, shift=dz, stops=stops)
