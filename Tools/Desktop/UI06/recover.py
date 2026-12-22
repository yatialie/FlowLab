"""Require independent B support to resume A or bridge short two-ended wrist gaps."""

import numpy as np
from .registration import PALM, rotate, project
from .sync import norm


def spans(x):
    return np.flatnonzero(np.diff(np.r_[0, x.astype(int), 0])).reshape(-1, 2)


def qualify(data, a, fit_a, mono, s, common, rot, center, f, c, drift, options):
    pose = mono["camera"]
    camera = rotate(pose - center[:, None, None], rot)
    uv = project(camera, f, c) + drift[:, None, None]
    delta = norm(uv[:, :, PALM].mean(2) - s["uv"][:, :, PALM].mean(2))
    xy = a["uv"][:, :, PALM].mean(2)
    scene = mono["world"][:, :, PALM].mean(2)
    size = np.array([data["width"], data["height"]])
    scale = norm(s["uv"][:, :, 9] - s["uv"][:, :, 0]).clip(0.075 * c[0], 0.35 * c[0])
    good = (delta < 0.62 * scale) & (s["q"] > 0.42) & common[:, None] & (camera[:, :, 0, 2] > 12)
    possible = (
        (a["q"] > 0.32) & a["obs"] & fit_a["valid"] & (pose[:, :, 0, 2] > 13) & (pose[:, :, 0, 2] < 95)
    )
    possible &= (xy > 0.02 * size).all(-1) & (xy < 0.98 * size).all(-1)
    valid = mono["valid"].copy()
    t = data["time"]
    # Only resume the already-selected side when its image and 3D track meet the second camera again.
    for h in range(2):
        if not valid[:, h].any():
            continue
        for i, k in spans(possible[:, h] & ~valid[:, h]):
            before = np.flatnonzero(valid[:i, h])
            if not len(before) or t[i] - t[before[-1]] > 0.90 or k - i < 4:
                continue
            if norm(scene[i, h] - scene[before[-1], h]) > 32:
                continue
            if (
                good[i:k, h].mean() < 0.72
                or not good[i : min(i + 4, k), h].all()
                or not (s["q"][before[-1] : i, h] > 0.32).mean() > 0.80
            ):
                continue
            # Require a short continuous run of evidence even after a single jump.
            bad = np.flatnonzero(norm(np.diff(scene[i:k, h], axis=0)) > 13)
            if len(bad):
                k = i + int(bad[0]) + 1
            valid[i:k, h] = good[i:k, h]
    return valid, good


def bridge(data, mono, valid, good, b, indices, common, rot, center, f, c, drift, final):
    from UI04.solver import fit

    t = data["time"]
    inferred = np.zeros_like(valid)
    candidates = []
    for h in range(2):
        for i, k in spans(~valid[:, h]):
            if not (i > 1 and k < len(t) - 1 and t[k] - t[i - 1] < 0.72):
                continue
            if not (good[i - 1, h] and good[k, h] and common[i - 1 : k + 1].all()):
                continue
            ids = indices[i - 1 : k + 1]
            if not ((b["q"][ids, h] > 0.38).all() and b["obs"][ids, h].all()):
                continue
            if np.max(norm(np.diff(b["uv"][ids, h, 0], axis=0))) > c[0] * 0.17:
                continue
            candidates.append((h, i, k))
    if not candidates:
        return inferred
    fit_b = fit([b])["xyz"].astype(float)
    for h, i, k in candidates:
        r = np.arange(i - 1, k + 1)
        ids = indices[r]
        # B measures finger articulation. A wrist depth in the gap remains an estimate.
        # Interpolate only its metric range, keeping the observed side-view wrist trajectory.
        w = ((t[r] - t[i - 1]) / (t[k] - t[i - 1]))[:, None]
        wrist = final[[i - 1, k], h, 0]
        ends = rotate(wrist - center[[i - 1, k]], rot[[i - 1, k]])
        depth = ends[0, 2] * (1 - w) + ends[1, 2] * w
        pix = b["uv"][ids, h, 0] - drift[r]
        cam = np.c_[((pix - c) / f) * depth, depth]
        cam += (1 - w) * (ends[0] - cam[0]) + w * (ends[1] - cam[-1])
        root = rotate(cam, rot[r].transpose(0, 2, 1)) + center[r]
        if np.max(norm(np.diff(root, axis=0))) > 9 or root[:, 2].min() < 14 or root[:, 2].max() > 100:
            continue
        xyz = fit_b[ids, h]
        rel = rotate(xyz - xyz[:, :1], rot[r].transpose(0, 2, 1))
        new = root[:, None] + rel
        # A large disagreement at either end means that B may have followed somebody else.
        if norm(new[[0, -1]] - final[[i - 1, k], h]).mean(-1).max() > 4.0:
            continue
        if not np.isfinite(new).all():
            continue
        final[i:k, h] = new[1:-1]
        inferred[i:k, h] = True
    return inferred
