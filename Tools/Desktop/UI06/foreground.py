"""Separate an operator's near hands from a second person holding a camera."""

import numpy as np
from .registration import PALM


def select(raw, data):
    if "depth" not in data or not len(raw["frame"]):
        return
    # Sample the inside of each candidate, not a whole bounding box.
    uv = raw["uv"][:, PALM]
    uv = 0.72 * uv + 0.28 * uv.mean(1, keepdims=True)
    pos = np.rint((uv + 0.5) * [256 / data["width"], 192 / data["height"]] - 0.5).astype(int)
    x, y = pos.transpose(2, 0, 1)
    inside = (x >= 0) & (y >= 0) & (x < 256) & (y < 192)
    ids = raw["frame"]
    ii = (ids[:, None], y.clip(0, 191), x.clip(0, 255))
    z = data["depth"][ii] * 0.001
    good = inside & (data["conf"][ii] > 0) & (z > 0.12) & (z < 3.0)
    predicted = raw["xyz"][:, PALM, 2].mean(1)
    med = np.ma.median(np.ma.masked_array(z, ~good), axis=1).filled(0)
    confident = (good.sum(1) >= 3) & (abs(med - predicted) < np.maximum(0.16, 0.45 * predicted))
    distance = np.where(confident, 0.77 * med + 0.23 * predicted, predicted)
    usable = (raw["measured"] > 0) & (raw["score"] > 0.27) & (distance > 0.12)
    n = int(raw["n"])
    # Require sustained competing detections on the same side before imposing a foreground band.
    near = np.full((n, 2), np.inf)
    far = np.zeros((n, 2))
    idx = (ids[usable], raw["side"][usable])
    np.minimum.at(near, idx, distance[usable])
    np.maximum.at(far, idx, distance[usable])
    rivals = (far > near * 1.48) & (far > near + 0.23)
    if rivals.sum() < max(6, 0.035 * n):
        return
    first = np.median(near[rivals])
    second = np.median(far[rivals])
    gate = min(0.96, max(first + 0.18, (first + second) * 0.5))
    reject = (distance > gate) & (predicted > first * 1.29)
    raw["measured"][reject] = 0
    data.setdefault("separation", []).append(
        dict(
            nearM=float(first),
            farM=float(second),
            thresholdM=float(gate),
            rejected=int(reject.sum()),
            confident=int(confident.sum()),
            candidates=len(distance),
        )
    )
