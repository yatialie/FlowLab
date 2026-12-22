"""Fuse synchronized observations in the primary camera. No change to the LiDAR root."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from .sync import synchronize, need, norm
from .registration import PALM, rotate, camera, project, spread
from UI04.palm import unit, world

FINGERS = np.array([4, 8, 12, 16, 20])


def sample(b, indices):
    return {
        k: b[k][indices] for k in ("x", "q", "obs", "visibility", "similarity", "uv", "rays", "weights")
    }


def combine(data, a, fit_a, mono, aux, b, options):
    from UI04.solver import fit

    j, common, sync = synchronize(data["time"], a, aux["time"], b)
    print("PAIR sync", sync, flush=True)
    s = sample(b, j)
    K = aux["K"][0]
    R, T, f, drift, reliable, geo = camera(data, mono, s, K, common)
    # Transformation from instantaneous phone camera coordinates to the auxiliary optical axes.
    rot = R @ data["R"]
    center = rotate(-T @ R - data["center"], data["R"].transpose(0, 2, 1))
    from .recover import qualify, bridge

    valid, good = qualify(data, a, fit_a, mono, s, common, rot, center, f, K[:2, 2], drift, options)
    resumed = valid & ~mono["valid"]
    origin = mono["camera"][:, :, PALM].mean(2)
    in_b = rotate(origin - center[:, None], rot)
    uv = s["uv"]
    anchor = uv[:, :, PALM].mean(2)
    # A common translation error is not finger motion. Recenter on the LiDAR palm and
    # preserve the directions of the measured B rays. Never transfer a B wrist depth.
    zoom = spread(
        project(rotate(mono["camera"][:, :, PALM] - center[:, None, None], rot), f, K[:2, 2])
    ) / spread(uv[:, :, PALM])
    zoom = zoom.clip(0.78, 1.28)
    local = project(in_b, f, K[:2, 2])[:, :, None] + (uv - anchor[:, :, None]) * zoom[..., None, None]
    rays = unit(np.concatenate([(local - K[:2, 2]) / f, np.ones_like(local[..., :1])], -1))
    rays = rotate(rays, rot.transpose(0, 2, 1))
    x = s["x"]
    x = rotate(x - x[:, :, PALM].mean(2, keepdims=True), rot.transpose(0, 2, 1)) + origin[:, :, None]
    # Use the quality of each view. A finger seen edge-on or estimated on the other side
    # of the hand has weaker influence. Reject mutually inconsistent observations.
    delta = norm((x - x[:, :, :1]) - (fit_a["xyz"] - fit_a["xyz"][:, :, :1]))
    visible = (0.45 + 0.55 * s["visibility"]) * (0.64 + 0.36 * s["similarity"])
    support = visible / (1 + (delta / 6.0) ** 4)
    wb = s["weights"] * support
    q_b = s["q"] * reliable
    q_b = np.minimum(q_b, a["q"] * 1.15)
    # No bridging through clock breaks, unsupported observations or weak hand-side matches.
    b_ok = reliable & (q_b > 0.20) & (wb[:, :, FINGERS].mean(2) > 0.085)
    alpha = gaussian_filter1d(b_ok.astype(float), 1.35, axis=0) * b_ok
    q_b *= alpha
    need(b_ok.sum() >= 24, "指节信息不足，保留原有单机手型。")
    rel_b = dict(
        x=x, center=center, rays=rays, obs=b_ok, weights=wb * alpha[..., None] * 1.85, q=q_b * 1.45
    )
    main = {**a, "weights": a["weights"] * 1.5, "q": a["q"] * 1.48}
    two = fit([main, rel_b])
    # Retain only estimates that improve the second view without a large first-view regression.
    before = fit_a["xyz"].astype(float)
    pred = two["xyz"].astype(float)
    proposed = pred - pred[:, :, :1] + before[:, :, :1]

    def miss(points, ray, c):
        y = points - c[:, None, None]
        return norm(y - ray * (y * ray).sum(-1, keepdims=True))

    def scores(p):
        am = miss(p, a["rays"], np.zeros_like(center))
        bm = miss(p, rays, center)
        return np.stack([am, bm], -1)

    base = scores(before)
    changed = scores(proposed)
    wt = np.stack([a["weights"], wb], -1)
    avg = lambda z: (z * wt).sum(2) / wt.sum(2).clip(0.01)
    diff = avg(changed) - avg(base)
    improve = (diff[..., 1] < -0.015) & (diff[..., 0] < 0.29) & (diff.sum(-1) < -0.008)
    motion = norm(proposed - before)
    ok = b_ok & improve & (motion.max(-1) < 4.8) & (motion.mean(-1) < 1.8)
    need(ok.sum() >= 12, "副机未带来足够可靠的独立信息，保留单机结果。")
    # Ease into short accepted runs. Interpolate unit segment directions and restore lengths.
    amount = (gaussian_filter1d(ok.astype(float), 1.1, axis=0) * ok)[..., None, None]
    pts = before + (proposed - before) * amount
    # Use rigid wrist rotation for the palm roots, and fixed segment lengths for the digits.
    from scipy.spatial.transform import Rotation

    delta_R = two["palm"] @ fit_a["palm"].swapaxes(-2, -1)
    vec = Rotation.from_matrix(delta_R.reshape(-1, 3, 3)).as_rotvec().reshape(len(pts), 2, 3)
    mat = (
        Rotation.from_rotvec((vec * amount[..., 0]).reshape(-1, 3))
        .as_matrix()
        .reshape(len(pts), 2, 3, 3)
    )
    p = pts[:, :, 1:].reshape(len(pts), 2, 5, 4, 3)
    old = before[:, :, 1:].reshape(p.shape)
    roots = before[:, :, :1] + (old[:, :, :, 0] - before[:, :, :1]) @ mat.swapaxes(-2, -1)
    seg = unit(np.diff(p, axis=3)) * norm(np.diff(old, axis=3))[..., None]
    p[:, :, :, 0] = roots
    p[:, :, :, 1:] = roots[:, :, :, None] + seg.cumsum(3)
    # Reject any post-constraint regression. Unsupported output is the bitwise original.
    final_diff = avg(scores(pts)) - avg(base)
    ok &= (final_diff[..., 1] < 0) & (final_diff[..., 0] < 0.30) & (final_diff.sum(-1) < 0)
    need(ok.sum() >= 12, "约束后没有可靠的双机增益，保留单机结果。")
    final = mono["camera"].copy()
    final[ok] += (pts - before)[ok]
    need(np.isfinite(final[ok]).all(), "副机关节解无效，保留单机结果。")
    inferred = bridge(data, mono, valid, good, b, j, common, rot, center, f, K[:2, 2], drift, final)
    source = ok | inferred | resumed
    state = mono["depth_state"].copy()
    from UI04.palm import correct

    if resumed.any():
        _, other, _ = correct(data, a, fit_a)
        state[resumed] = other[resumed]
    shift = mono["shift"].copy()
    shift[inferred] = 0.0
    scene = world(final, data)
    pose = (scene - data["center"][0]) @ data["R"][0] if options["stabilize"] else final
    result = {
        **mono,
        "camera": final,
        "world": scene,
        "pose": pose,
        "valid": valid | inferred,
        "secondary": inferred,
        "depth_state": state,
        "shift": shift,
    }
    info = dict(
        enabled=True,
        sync=sync,
        geo=geo,
        used=source.sum(0).tolist(),
        available=int(b_ok.sum()),
        adjusted=ok.sum(0).tolist(),
        resumed=resumed.sum(0).tolist(),
        inferred=inferred.sum(0).tolist(),
        output=result["valid"].sum(0).tolist(),
        auxiliary=b["obs"].sum(0).tolist(),
        total=len(aux["time"]),
        primary=mono["valid"].sum(0).tolist(),
    )
    return (
        result,
        info,
        dict(
            aux_id=j,
            common=common,
            accepted=source,
            adjusted=ok,
            resumed=resumed,
            inferred=inferred,
            eligible=b_ok,
            drift_px=drift,
            rot=rot,
            center=center,
            before=before,
            after=pts,
            scale=zoom,
            dt=aux["time"][j] - (data["time"] * sync["rate"] + sync["offset"]),
        ),
    )
