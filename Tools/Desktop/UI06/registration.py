"""Estimate an auxiliary camera from common palm observations in the ARKit session.
No room markers, learned background, or test labels are used. The camera estimate is
only a local registration of the hands. Never use it to survey a room.
"""

import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d
from .sync import need, norm

PALM = [0, 5, 9, 13, 17]


def rotate(x, R):
    return np.einsum("n...j,nij->n...i", x, R)


def rigid(src, dest):
    # Proper rotation, never repair a mirrored recording with a reflection.
    u, _, vt = np.linalg.svd(dest.T @ src)
    return u @ np.diag([1.0, 1.0, np.linalg.det(u @ vt)]) @ vt


def project(x, f, c):
    return x[..., :2] / np.maximum(2, x[..., 2:]) * f + c


def centered(x):
    return x - x.mean(axis=-2, keepdims=True)


def spread(x):
    return np.sqrt(np.mean(norm(centered(x)) ** 2, axis=-1)).clip(0.5)


def camera(data, mono, b, K, common):
    c = K[:2, 2]
    f0 = K[0, 0]
    world = mono["world"][:, :, PALM]
    pix = b["uv"][:, :, PALM]
    side = b["x"][:, :, PALM]
    ok = common[:, None] & mono["valid"] & b["obs"] & (b["q"] > 0.28) & (spread(pix) > c[0] * 0.020)
    need(ok.sum() >= 32, "同侧掌部有效匹配不足，已使用主机结果。")
    z = world[ok]
    y = side[ok]
    xy = pix[ok]
    src = centered(z) / spread(z)[:, None, None]
    dst = centered(y) / spread(y)[:, None, None]
    base = rigid(src.reshape(-1, 3), dst.reshape(-1, 3))
    quality = np.mean(norm(src @ base.T - dst), axis=-1)
    good = quality < 0.54
    need(good.sum() >= 25 and good.mean() > 0.38, "左右手朝向或两个机位的几何关系不一致。")
    base = rigid(src[good].reshape(-1, 3), dst[good].reshape(-1, 3))
    origin = np.median(z[good].mean(1), 0)
    rel = (z - origin) @ base.T
    shift = np.median((y - rel)[good].mean(1), 0)
    need(shift[2] > 15.0, "副机位于无效深度。")
    # Robust registration, with a bounded unknown focal length. Use only palms for calibration.
    sub = np.flatnonzero(good)
    step = max(1, len(sub) // 320)
    sub = sub[::step]
    scale = spread(xy[sub])[:, None, None].clip(12)

    def fun(v):
        R = Rotation.from_rotvec(v[:3]).as_matrix()
        cam = rel[sub] @ R.T + v[3:6]
        diff = (project(cam, f0 * np.exp(v[6]), c) - xy[sub]) / scale
        return np.r_[
            diff.ravel(),
            np.repeat(v[:3] * 2.0, 25),
            np.repeat(v[6] * 1.2, 12),
            np.minimum(cam[..., 2] - 12, 0).ravel(),
        ]

    init = np.r_[np.zeros(3), shift, 0.0]
    opt = least_squares(
        fun,
        init,
        x_scale="jac",
        bounds=([-1, -1, -1, -350, -350, 12, -0.65], [1, 1, 1, 350, 350, 550, 0.75]),
        loss="soft_l1",
        f_scale=0.45,
        max_nfev=68,
    )
    v = opt.x
    R = Rotation.from_rotvec(v[:3]).as_matrix() @ base
    f = f0 * np.exp(v[6])
    T = v[3:6] - R @ origin
    cam = world @ R.T + T
    pred = project(cam, f, c)
    residual = pix - pred
    # A loose, smoothly varying principal-ray correction tracks small hand-held jitter.
    # It cannot establish an independent moving camera trajectory.
    gap = norm(residual.mean(2)) / spread(pix)
    weight = ok / (1 + (gap / 1.2) ** 4)
    fps = 1.0 / np.median(np.diff(data["time"]))

    def smooth(x):
        return gaussian_filter1d(x, max(1.0, 0.19 * fps), axis=0, mode="nearest")

    drift = smooth((residual.mean(2) * weight[..., None]).sum(1)) / smooth(weight.sum(1))[:, None].clip(
        0.1
    )
    drift = np.clip(drift, -0.075 * c[0], 0.075 * c[0])
    error = norm(residual.mean(2) - drift[:, None]) / spread(pix)
    delta = norm(centered(pred) - centered(pix)).mean(2) / spread(pix)
    orient = norm(
        centered(world) @ R.T / spread(world)[..., None, None]
        - centered(side) / spread(side)[..., None, None]
    ).mean(2)
    stable = (error < 1.28) & (orient < 0.66) & (delta < 0.52) & (gap < 2.25) & (cam[..., 2].min(2) > 12)
    reliable = ok & stable
    need(
        reliable.sum() >= max(24, 0.5 * ok.sum()) and np.median(error[ok]) < 0.87,
        "副机移动、视角或同步误差过大，保留单机 LiDAR 结果。",
    )
    stats = dict(
        matches=int(ok.sum()),
        aligned=int(reliable.sum()),
        focal=float(f),
        palmPx=float(np.median(norm(residual.mean(2) - drift[:, None])[ok])),
        shape=float(np.median(delta[ok])),
        rotation=R.tolist(),
        translationCm=T.tolist(),
    )
    print("PAIR geometry", stats, flush=True)
    return R, T, f, drift, reliable, stats
