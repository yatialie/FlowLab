"""Fixed length finger refinement. Metric output and the shorter preview skeleton are solved separately."""

import numpy as np
from UI04.palm import norm, unit
from UI06.registration import PALM, project, rotate, spread


def bundle(data, obs, aux, b, link, base, info):
    """A two-view angular update for each finger; only rays supported by both hands' cameras."""
    from UI04.solver import torch, ft, arr, rot, robust

    x = base["camera"]
    n = len(x)
    j = link["aux_id"]
    centre = link["center"]
    R = link["rot"]
    f = info["geo"]["focal"]
    ub = b["uv"][j]
    cam = rotate(x - centre[:, None, None], R)
    pred = project(cam, f, aux["K"][0, :2, 2])
    scale = (spread(pred[:, :, PALM]) / spread(ub[:, :, PALM])).clip(0.8, 1.2)
    ub = pred[:, :, PALM].mean(2, keepdims=True) + scale[..., None, None] * (
        ub - ub[:, :, PALM].mean(2, keepdims=True)
    )
    rb = rotate(
        unit(np.concatenate([(ub - aux["K"][0, :2, 2]) / f, np.ones_like(ub[..., :1])], -1)),
        R.transpose(0, 2, 1),
    )
    ra = obs["rays"]
    valid = (link["eligible"] | link["resumed"]) & base["valid"] & ~base["secondary"]

    # For a suspect ray, fall back to the original dual-view estimate. Joint order is wrist-first.
    def error(y, ray):
        return norm(y - (y * ray).sum(-1, keepdims=True) * ray)

    qa = obs["weights"] / (1 + (error(x, ra) / 2.0) ** 4)
    qb = b["weights"][j] / (1 + (error(x - centre[:, None, None], rb) / 3.25) ** 4)
    q = np.minimum(qa, qb)[:, :, 4::4] * valid[..., None]
    enabled = q > 0.065
    if not enabled.any():
        return x.copy(), np.zeros_like(enabled)
    ids = np.nonzero(enabled)

    def shape(y):
        return y[:, :, 1:].reshape(n, 2, 5, 4, *y.shape[3:])[ids]

    p = ft(shape(x))
    dirs = p[:, 1:] - p[:, :-1]
    a = ft(shape(ra))
    b = ft(shape(rb))
    c = ft(centre[ids[0]])[:, None]
    wa = ft(shape(qa))
    wb = ft(shape(qb))
    tip = ft([0.0, 0.24, 0.49, 1.0])
    offset = torch.zeros_like(dirs, requires_grad=True)

    def decode():
        rays = (rot(offset * 0.13) @ dirs[..., None])[..., 0]
        return torch.cat((p[:, :1], p[:, :1] + rays.cumsum(1)), 1)

    def dist(y, r):
        return robust(y - (y * r).sum(-1, keepdim=True) * r, 0.85)

    opt = torch.optim.Adam([offset], lr=0.13, foreach=False)
    for i in range(32):
        if i == 18:
            opt.param_groups[0]["lr"] = 0.038
        pts = decode()
        loss = ((dist(pts, a) * wa * 1.55 + dist(pts - c, b) * wb * 0.86) * tip).sum()
        loss += 0.076 * offset.square().sum() + 0.13 * torch.diff(offset, dim=1).square().sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    adj = np.zeros_like(x)
    adj[ids[0][:, None], ids[1][:, None], 1 + 4 * ids[2][:, None] + np.arange(4)] = arr(decode() - p)
    # Smooth only the correction. Do not carry it over to missing frames.
    from scipy.ndimage import gaussian_filter1d

    adj = gaussian_filter1d(adj, 1.0, axis=0)
    raw = x[:, :, 1:].reshape(n, 2, 5, 4, 3)
    guess = raw + adj[:, :, 1:].reshape(raw.shape)
    length = norm(np.diff(raw, axis=-2))
    seg = unit(np.diff(guess, axis=-2)) * length[..., None]
    guess[:, :, :, 1:] = raw[:, :, :, :1] + seg.cumsum(3)
    out = x.copy()
    out[:, :, 1:] = guess.reshape(n, 2, 20, 3)

    def ea(v):
        return error(v, ra)[:, :, 4::4]

    def eb(v):
        return error(v - centre[:, None, None], rb)[:, :, 4::4]

    da = ea(out) - ea(x)
    db = eb(out) - eb(x)
    keep = enabled & (da < 0.15) & (da + db < -0.015) & (norm(guess - raw).max(3) < 1.8)
    out[:, :, 1:] = np.where(keep[..., None, None], guess, raw).reshape(n, 2, 20, 3)
    return out, keep


def constrain(x, events, *, preview=False, correction=None):
    """IK with contact at the pad, not at the last phalanx joint. Wrist positions are invariant."""
    if not events:
        return x.copy()
    from UI04.solver import torch, ft, arr, rot

    n = len(x)
    keys = np.array([[e[k] for k in ("t", "h", "u", "k", "v")] for e in events], int)
    t, h, u, k, v = keys.T
    samples = np.unique((t[:, None] + np.arange(-3, 4)).clip(0, n - 1))
    f = np.searchsorted(samples, t)
    m = len(samples)
    left = (f, h, u)
    right = (f, k, v)
    root = ft(x[samples, :, 0])
    p = ft(x[samples, :, 1:].reshape(m, 2, 5, 4, 3))
    origin = p[:, :, :, 0] - root[:, :, None]
    segments = p[:, :, :, 1:] - p[:, :, :, :-1]
    length = torch.linalg.vector_norm(segments, dim=-1).clamp_min(0.01)
    dirs = segments / length[..., None]
    # Thumb, index, middle, ring, little. The preview mesh extends beyond its nominal tip bones.
    radius = ft([0.76, 0.635, 0.60, 0.57, 0.50] if preview else [0.83, 0.71, 0.70, 0.67, 0.57])
    skin = ft([0.385, 0.25, 0.125, 0.025, 0.29] if preview else [0.0] * 5)
    gap = ft([e["gap"] for e in events]) * (0.82 if preview else 1.0)
    ab = dirs[:, :, :, -1]
    # Only choose the normal from finger orientations; estimated inter-hand depth is often biased.
    normal = torch.nn.functional.normalize(ab[left] - ab[right], dim=-1)
    desired = (radius[u] + radius[v] + gap)[:, None] * normal
    if correction is not None:
        desired = desired + ft(correction)
    alpha = torch.zeros((m, 2, 3), requires_grad=True)
    beta = torch.zeros((m, 2, 5, 3, 3), requires_grad=True)
    step = ft([0.24, 0.19, 0.13])[None, None, None, :, None]

    def decode():
        rigid = rot(alpha * 0.075)
        delta = rot(beta * step)
        # Proximal rotations affect all descendants.
        d0 = delta[:, :, :, 0]
        d1 = d0 @ delta[:, :, :, 1]
        d2 = d1 @ delta[:, :, :, 2]
        rr = rigid[:, :, None, None] @ torch.stack((d0, d1, d2), dim=3)
        new_dirs = (rr @ dirs[..., None])[..., 0]
        starts = root[:, :, None] + (rigid[:, :, None] @ origin[..., None])[..., 0]
        joints = torch.cat(
            [starts[:, :, :, None], starts[:, :, :, None] + (new_dirs * length[..., None]).cumsum(3)],
            dim=3,
        )
        pads = joints[:, :, :, -1] + (skin - radius)[None, None, :, None] * new_dirs[:, :, :, -1]
        return joints, pads

    opt = torch.optim.Adam([alpha, beta], lr=0.11, foreach=False)
    rows = np.flatnonzero(np.diff(samples) == 1)
    # Ease the angle correction into adjacent samples; invalid output remains masked.
    for i in range(130):
        if i in (50, 90, 117):
            opt.param_groups[0]["lr"] *= 0.38
        pos, ball = decode()
        residual = ball[right] - ball[left] - desired
        loss = (residual.square().sum(-1)).sum() * 65
        loss += 2.8 * alpha.square().sum() + 0.50 * beta.square().sum()
        loss += 0.055 * (pos - p).square().sum()
        loss += 0.85 * beta[:, :, :, 1:, 2].square().sum()
        for change in (alpha, beta):
            dv = change[rows + 1] - change[rows]
            loss += 0.59 * dv.square().sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    updated = arr(decode()[0])
    final = x.copy()
    final[samples, :, 1:] = updated.reshape(m, 2, 20, 3)
    if not np.isfinite(final).all():
        raise ValueError("指尖约束没有收敛。")
    return final


def preview_pose(points, events, options, valid, direct, size, focal, fps, risk):
    """Calibrate virtual scene scale with the two *bind* poses. Never rescale saved real coordinates."""
    from UI04.contour import retarget
    from UI04.observations import static_hand
    from surface import input0

    roots, parts = static_hand()
    model = norm(input0["J"][:, 0]) + norm(input0["E"]).sum(1)
    ratio = float(np.median(model[[4, 0, 1, 2, 3]] / (norm(roots) + parts.sum(2))))
    rig = retarget(points * ratio, valid, direct, size, focal, fps, risk)
    if not events:
        return rig, ratio
    ref = rig["kps"][:, ::-1][:, :, np.argsort(np.r_[0, 5:21, 1:5])]
    from .surface_fit import adjust

    correction = np.zeros((len(events), 3))
    for iteration in range(4):
        fixed = constrain(ref, events, preview=True, correction=correction)
        rig = retarget(fixed, valid, direct, size, focal, fps, risk)
        if iteration < 3:
            delta, _ = adjust(rig, events, iteration == 0)
            correction += delta * 0.94
    return rig, ratio
