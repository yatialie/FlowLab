"""Match recording clocks by view-invariant hand articulation. All times are in seconds."""

import numpy as np
from scipy.signal import correlate
from scipy.optimize import minimize


class UnsupportedPair(ValueError):
    """No independent observation may be used when synchronization or geometry is ambiguous."""


def need(ok, why):
    if not ok:
        raise UnsupportedPair(why)


def norm(x):
    return np.linalg.norm(x, axis=-1)


def descriptors(obs):
    x = obs["x"]
    # The distances encode flexion and opposition without requiring common camera coordinates.
    lengths = norm(x[:, :, 9] - x[:, :, 0]) + norm(x[:, :, 5] - x[:, :, 17])
    tips = x[:, :, 4::4]
    a, b = np.triu_indices(5, 1)
    d = np.concatenate(
        (norm(tips - x[:, :, :1]), norm(tips[:, :, a] - tips[:, :, b]), norm(tips - x[:, :, 1::4])),
        axis=-1,
    )
    q = obs["q"]
    valid = (q > 0.20) & obs["obs"] & (lengths > 6) & (lengths < 32)
    d = d / lengths[..., None].clip(4)
    for h in range(2):
        keep = valid[:, h]
        if keep.sum() < 10:
            d[:, h] = 0
            valid[:, h] = False
            continue
        med = np.median(d[keep, h], 0)
        scale = np.std(np.clip(d[keep, h] - med, -0.7, 0.7), 0).clip(0.095)
        d[:, h] = np.clip((d[:, h] - med) / scale, -2.7, 2.7)
    d[~valid] = 0
    return d, valid


def ref_grid(t, x, ok, rate):
    grid = np.arange(0, t[-1], 1.0 / rate)
    near = nearest(t, grid)
    valid = ok[near] & (abs(t[near] - grid) < 0.08)[:, None]
    return (x[near] * valid[..., None]).reshape(len(grid), -1), valid


def nearest(times, samples):
    j = np.searchsorted(times, samples).clip(1, len(times) - 1)
    return np.where(abs(samples - times[j - 1]) <= abs(samples - times[j]), j - 1, j)


def synchronize(ta, a, tb, b):
    # Masked normalized correlation, followed by continuous affine clock refinement.
    xa, qa = descriptors(a)
    xb, qb = descriptors(b)
    hz = 30
    ga, ma = ref_grid(ta, xa, qa, hz)
    gb, mb = ref_grid(tb, xb, qb, hz)
    need(min(len(ga), len(gb)) >= 48, "两路共同动作不足，请连续拍摄几秒有变化的手势。")

    def xcorr(b, a):
        return sum(
            correlate(u, v, "full", method="fft") for u, v in zip(b.astype(float).T, a.astype(float).T)
        )

    def energy(g):
        return (g.reshape(len(g), 2, -1) ** 2).sum(-1)

    support = xcorr(mb, ma)
    score = xcorr(gb, ga) / np.sqrt((xcorr(mb, energy(ga)) * xcorr(energy(gb), ma)).clip(1.0e-5))
    need(support.max() >= 36, "双机没有足够的同侧手部观测。")
    score = np.where(support > max(32, 0.50 * support.max()), score, -1.0)
    shift = (np.arange(len(score)) - len(ga) + 1) / hz
    best = np.argmax(score)
    peak = float(score[best])
    rival = float(np.max(score[abs(shift - shift[best]) > 0.38], initial=-1.0))
    need(
        peak > 0.49 and peak - rival > 0.055,
        "手势同步不明确，请检查是否同一次拍摄，并在开头做不同的开合手势。",
    )
    seed = shift[best]
    anchor = float(np.median(ta))

    def objective(params, mask=None):
        off, rate = params
        t = ta + seed + off + rate * (ta - anchor)
        j = np.searchsorted(tb, t).clip(1, len(tb) - 1)
        alpha = ((t - tb[j - 1]) / (tb[j] - tb[j - 1])).clip(0, 1)
        both = qa & qb[j] & qb[j - 1] & (t > tb[0])[:, None] & (t < tb[-1])[:, None]
        if mask is not None:
            both &= mask[:, None]
        mix = xb[j - 1] + (xb[j] - xb[j - 1]) * alpha[:, None, None]
        diff = xa[both] - mix[both]
        if len(diff) < 15:
            return 2.0
        # Robust L1-like loss avoids pulling a clock towards one mistracked fingertip.
        return float((np.sqrt(diff**2 + 0.18**2) - 0.18).mean() + 0.34 * abs(rate))

    step = 1 / hz
    init = [0, 0]
    bestcost = objective(init)
    for delta in np.arange(-0.14, 0.141, step * 0.5):
        z = objective((delta, 0))
        if z < bestcost:
            bestcost = z
            init = [delta, 0]
    opt = minimize(
        objective,
        init,
        method="Powell",
        bounds=[(-0.22, 0.22), (-0.024, 0.024)],
        options={"xtol": 0.0002, "ftol": 0.00002, "maxiter": 14},
    )
    off, drift = opt.x if opt.fun < bestcost else init
    if objective((off, 0)) <= objective((off, drift)) + 0.0018:
        drift = 0.0
    start = float(seed + off - drift * anchor)
    scale = float(1 + drift)
    t = ta * scale + start
    j = nearest(tb, t)
    common = (t >= 0) & (t <= tb[-1]) & (abs(tb[j] - t) < 0.065)
    need(common.sum() >= 32, "没有足够的同步区间。")
    return (
        j,
        common,
        dict(
            offset=start,
            rate=scale,
            peak=peak,
            rival=rival,
            pairs=int(common.sum()),
            gridMs=float(1000 * np.median(abs(t[common] - tb[j[common]]))),
        ),
    )
