"""Measure and refine separations on distal skinned vertices and nail plates, in centimetres."""

import numpy as np
from scipy.sparse import csr_matrix
from functools import lru_cache
from surface import skin, nail, A, xflips
from stream import C, resolve
from UI04.palm import unit


@lru_cache(maxsize=10)
def tips(u, with_nails=True):
    # Thumb first in sensor space, last in Contour8.
    idx = 4 + ((u + 4) % 5) * 3
    result = []
    for obj in [skin, nail] if with_nails else [skin]:
        mask = obj["W"][:, idx] > 0.66
        w = obj["W"][mask]
        v = obj["V"][mask]
        result.append(
            csr_matrix((w[:, :, None] * np.c_[v, np.ones(len(v))][:, None]).reshape(len(v), -1))
        )
    return result


def transforms(p, q):
    flip = np.repeat(xflips, len(A), axis=0)
    x = q * flip[None, :, None]
    t = p - (x @ np.tile(A, (2, 1))[..., None])[..., 0]
    mat = np.concatenate((x, t[..., None]), axis=-1).reshape(len(p), 2, len(A), 3, 4)
    return mat[:, ::-1].transpose(0, 1, 2, 4, 3).reshape(len(p), 2, -1, 3) @ C


def pad(mat, digit, with_nails=True):
    return np.vstack([w @ mat for w in tips(digit, with_nails)])


def separate(left, right):
    # Find a separating plane by maximising clearance on the unit sphere.
    # Negative clearance is a convex-hull overlap, not a mesh penetration count.
    center = left.mean(0)
    l = left - center
    r = right - center
    axis = unit(r.mean(0))
    theta = np.arange(18) * np.pi / 9
    for radius in (1.6, 0.68, 0.26, 0.105, 0.042, 0.016, 0.006):
        i = unit(np.cross(axis, np.eye(3)[np.argmin(abs(axis))]))
        j = np.cross(axis, i)
        circle = np.cos(theta)[:, None] * i + np.sin(theta)[:, None] * j
        trials = unit(np.vstack((axis, axis + circle * radius, axis + circle * radius * 0.5)))
        gap = (r @ trials.T).min(0) - (l @ trials.T).max(0)
        m = int(np.argmax(gap))
        axis = trials[m]
    return float(gap[m]), axis


def clearance(mats, events, with_nails=True):
    dist = []
    direction = []
    for e in events:
        mat = mats[e["t"]]
        a = pad(mat[e["h"]], e["u"], with_nails)
        b = pad(mat[e["k"]], e["v"], with_nails)
        d, n = separate(a, b)
        dist.append(d)
        direction.append(n)
    return np.asarray(dist), np.array(direction)


def avoid_nail(mats, events, d):
    # Find a nearby contact plane supported by the finger pads instead of just a protruding nail.
    # The small tangential motion is solved by rotating the digit chain in the next IK pass.
    step = np.zeros((len(events), 3))
    angles = np.arange(28) * np.pi / 14
    for idx, e in enumerate(events):
        mat = mats[e["t"]]
        if not e["closed"]:
            continue
        a = pad(mat[e["h"]], e["u"])
        b = pad(mat[e["k"]], e["v"])
        sa = pad(mat[e["h"]], e["u"], False)
        sb = pad(mat[e["k"]], e["v"], False)
        ds, n = separate(sa, sb)
        if ds < d[idx] + 0.055:
            continue
        i = unit(np.cross(n, np.eye(3)[np.argmin(abs(n))]))
        j = np.cross(n, i)
        circle = np.cos(angles)[:, None] * i + np.sin(angles)[:, None] * j
        rays = unit(np.vstack([n] + [n + circle * r for r in np.arange(0.15, 1.36, 0.15)]))
        x = sa @ rays.T
        y = sb @ rays.T
        extra = (a @ rays.T).max(0) - (b @ rays.T).min(0) - x.max(0) + y.min(0)
        tr = sa[x.argmax(0)] - sb[y.argmin(0)] + rays * (extra + 0.008)[:, None]
        energy = (tr**2).sum(1) + (extra * 15) ** 2 + 0.28 * ((rays - n) ** 2).sum(1)
        q = np.argmin(energy)
        if energy[q] < 1.8:
            step[idx] = tr[q]
    return step


def adjust(rig, events, tip_plane=False):
    p, q, *_ = resolve(rig)
    mats = transforms(p, q)
    d, n = clearance(mats, events)
    true = np.array([e["closed"] for e in events])
    desired = np.where(true, 0.006, np.maximum(0.065, np.array([e["gap"] for e in events]) * 0.82))
    step = (desired - d).clip(-0.78, 0.62)[:, None] * n
    if tip_plane:
        moves = avoid_nail(mats, events, d)
        step = np.where((np.abs(moves).sum(1) > 0)[:, None], moves, step)
    return step, d
