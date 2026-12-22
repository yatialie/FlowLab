"""Forward / mirrored hand observations for one sensor recording, in optical centimetres."""

from pathlib import Path
import json
import numpy as np
import cv2
from scipy.spatial.transform import Rotation as Rot
from fusion import norm, unit, path_indices
from joints import basis
from UI02.stream import digest
from UI04.sensor import check

Q = Path(__file__).resolve().parents[3] / "Hands/LensLab/QA"


def load(path):
    if not path.is_file():
        raise ValueError("缺少本机手模标定文件，请检查 Hands/LensLab/QA。")
    return json.loads(path.read_text(encoding="utf-8-sig"))


DIGITS = ("thumb", "index", "middle", "ring", "pinky")
G = np.array([[1.0, 0, 0], [0, 0, -1], [0, -1, 0]])


def static_hand():
    model = load(Q / "neutral.json")
    names = model["bones"]
    x = np.array(model["transforms"])
    end = load(Q / "lengths.json")
    pts = np.zeros((1, 2, 21, 3))
    for h, t in enumerate(["l", "r"]):
        for d, tag in enumerate(DIGITS):
            cols = [names.index(tag + "_0" + str(i) + "_" + t) for i in (1, 2, 3)]
            q = pts[0, h, 1 + d * 4 : 1 + (d + 1) * 4]
            q[:3] = (x[cols, :3] - x[names.index("hand_" + t), :3]) @ G
            q[3] = (
                q[2]
                + (Rot.from_quat(x[cols[-1], 3:7]).as_matrix()[:, 0] @ G)
                * (1 - 2 * h)
                * end[tag + "_03_" + t][0]
                * 100
            )
    local = pts @ basis(pts)
    return local[0, :, 1::4], norm(np.diff(local[0, :, 1:].reshape(2, 5, 4, 3), axis=2))


def fill(x, ok):
    out = x.copy()
    for h in range(2):
        j = np.flatnonzero(ok[:, h])
        if not len(j):
            continue
        indices = np.arange(len(x))
        right = np.minimum(np.searchsorted(j, indices), len(j) - 1)
        left = (right - 1).clip(0)
        best = np.where(abs(indices - j[left]) <= abs(indices - j[right]), left, right)
        out[:, h] = x[j[best], h]
    return out


def appearance(file, pixels, valid):
    # Learn a broad colour distribution around likely palm pixels in this video only.
    # Downweight vertices that land on a different material. No manual masks or colours.
    v = cv2.VideoCapture(str(file), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 3])
    v.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
    colors = []
    pattern = np.array([[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]], dtype=float)
    for i, uv in enumerate(pixels):
        ok, im = v.read()
        check(ok, "手部颜色采样解码失败。")
        radius = np.clip(norm(uv[:, 9] - uv[:, 0]) * 0.052, 3, 18)
        pos = np.rint(uv[:, :, None, :] + pattern * radius[:, None, None, None]).astype(int)
        bgr = im[pos[..., 1].clip(0, im.shape[0] - 1), pos[..., 0].clip(0, im.shape[1] - 1)].astype(
            float
        )
        colors.append(np.median(bgr, 2))
    v.release()
    rgb = np.stack(colors)
    chroma = (rgb + 6) / (rgb.sum(-1, keepdims=True) + 18)
    pool = chroma[valid][:, [0, 1, 5, 9, 13, 17]].reshape(-1, 3)
    # Most recurrent chromaticity in the samples; robust to background and highlights.
    bins, edges = np.histogramdd(pool, bins=(13, 13, 13), range=[(0.0, 1.0)] * 3)
    center = (np.array(np.unravel_index(bins.argmax(), bins.shape)) + 0.5) / 13
    good = pool[norm(pool - center) < 0.11]
    med = np.median(good, axis=0) if len(good) else center
    similarity = 1 / (1 + (norm(chroma - med) / 0.13) ** 3)
    return similarity


def extract(folder, file, data, cut, *, selector=None):
    K = data["K"]
    n = len(K)
    checksum = digest(file)
    fx = float(np.median(K[:, 0, 0]))
    center = np.median(K[:, :2, 2], 0)
    C0, R0 = np.zeros((n, 3)), np.eye(3)
    passes = []
    for tag in ["ahead", "return"]:
        raw = dict(np.load(folder / (tag + ".npz"), allow_pickle=False))
        check(
            json.loads(str(raw["config"]))["sha"] == checksum and int(raw["n"]) == n,
            "手部识别帧与视频不一致。",
        )
        if selector is not None:
            selector(raw, data)
        if not len(raw["side"]):
            # A failed pass must not index an empty observation array.
            passes.append(
                (
                    np.zeros((n, 2, 21, 3)),
                    np.zeros((n, 2, 21, 2)),
                    np.zeros((n, 2, 21)),
                    np.zeros((n, 2)),
                    np.zeros((n, 2), bool),
                )
            )
            continue
        ids = path_indices(raw, cut)
        on = ids >= 0
        ind = ids.clip(min=0)
        x = raw["xyz"][ind].astype(float) * 100
        pix = raw["uv"][ind].astype(float)
        viz = raw["visibility"][ind]
        conf = raw["score"][ind]
        inside = np.mean(((pix >= 0) & (pix < center * 2)).all(-1), axis=2)
        # Local metric to RGB agreement. No clamp on actual speed if locally supported.
        error = np.median(norm((pix - center) / fx * x[..., 2:] - x[..., :2]), axis=2)
        stress = np.zeros_like(conf)
        c = x[:, :, [0, 5, 9, 13, 17]].mean(2)
        stress[1:-1] = norm(c[2:] + c[:-2] - 2 * c[1:-1]) * (on[2:] & on[1:-1] & on[:-2])
        w = (
            on
            * conf**1.5
            * (0.2 + 0.8 * inside)
            / np.sqrt((1 + (error / 2.0) ** 2) * (1 + (stress / 5.0) ** 2))
        )
        passes.append((x, pix, viz, w, on))
    a, b = passes
    both = a[4] & b[4]
    obs = a[4] | b[4]
    # Never merge two competing tracks in widely different image regions.
    too_far = both & (norm(a[1] - b[1]).mean(2) > center[0] * 0.105)
    a[3][too_far & (b[3] > a[3])] = 0
    b[3][too_far & (a[3] > 0)] = 0
    beta = b[3] / (a[3] + b[3]).clip(1.0e-7)

    def mix(j):
        alpha = beta[(...,) + (None,) * (a[j].ndim - 2)]
        return fill(a[j] * (1 - alpha) + b[j] * alpha, obs)

    x, pix, viz = map(mix, range(3))
    # Unobserved sides have zero weight and remain invalid. A neutral dummy basis prevents a singular matrix.
    for hand in range(2):
        if not obs[:, hand].any():
            side = 1 - hand
            if not obs[:, side].any():
                raise ValueError("整段未检出近景手部，请让手完整入画并改善光线。")
            x[:, hand] = x[:, side]
            x[:, hand, :, 0] *= -1
            pix[:, hand] = pix[:, side]
            pix[:, hand, :, 0] = center[0] * 2 - pix[:, hand, :, 0]

    sim = appearance(file, pix, obs)
    relgap = norm((a[0] - a[0][:, :, :1]) - (b[0] - b[0][:, :, :1]))
    bias = np.where(both[..., None], 1.0 / np.sqrt(1.0 + (relgap / 3.0) ** 2), 0.78)
    qc = obs * np.maximum(a[3], b[3]) ** 0.75
    qc *= np.where(both, 0.98, 0.72)
    qc *= 0.62 + 0.38 * sim.mean(2)
    wt = (0.55 + 0.45 * viz) * (0.28 + 0.72 * sim) * bias
    wt *= np.where(((pix >= 0) & (pix < center * 2)).all(-1), 1.0, 0.08)
    wt[:, :, 0] = 0.85
    wt[:, :, 5::4] = 0.34 + 0.55 * wt[:, :, 5::4]
    wt *= qc[..., None]
    scale = 1.0
    origin = K[:, None, None, :2, 2]
    focus = np.stack((K[:, 0, 0], K[:, 1, 1]), 1)[:, None, None, :]
    rays = unit(np.concatenate([(pix - origin) / focus, np.ones_like(pix[:, :, :, :1])], axis=-1)) @ R0
    out = dict(
        center=C0,
        R=R0,
        uv=pix,
        x=x,
        rays=rays,
        q=qc,
        weights=wt,
        obs=obs,
        scale=scale,
        visibility=viz,
        similarity=sim,
    )
    return out
