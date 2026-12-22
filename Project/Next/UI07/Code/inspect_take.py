"""Read-only checks of the two views and the saved pre-change run."""

from pathlib import Path
import sys, os, numpy as np

R = Path(__file__).resolve().parents[4]
P = R / "Project/Next/UI06/Runs"
D = Path(__file__).resolve().parents[1] / "Runs"
sys.path[:0] = [str(R / "Tools/Desktop"), str(R / "Hands/AutoHands8/Tools")]
from surface import input0, skin, nail, rest


def inputs():
    def load(s):
        return dict(np.load(P / (s + ".npz"), allow_pickle=False))

    a, b, m, f = map(load, ("A/obs", "B/obs", "mapping", "fusion"))
    dat = load("A/data")
    aux = load("B/data")
    dat["video"] = P / "A/phone.mp4"
    aux["video"] = Path(os.environ["PAIR_RGB"])
    for d in [aux, dat]:
        for k in ("width", "height", "samples"):
            d[k] = int(d[k])
    return dat, aux, a, b, m, f


if __name__ == "__main__":
    dat, aux, a, b, m, f = inputs()
    for digit in range(5):
        j = 4 + digit * 3
        v = input0["E"][digit, 2]
        for name, mesh in [("s", skin), ("n", nail)]:
            pts = mesh["V"][mesh["W"][:, j] > 0.75] - rest[j]
            if not len(pts):
                continue
            along = pts @ v / np.linalg.norm(v)
            print(
                digit,
                name,
                len(pts),
                "bone",
                np.round(v, 2),
                "ext",
                np.round(np.percentile(along, [0, 80, 95, 100]), 2),
                "tip",
                np.round(pts[along > along.max() - 0.09].mean(0), 2),
            )

    def pairs(z):
        x = z[:, :, 4::4]
        dd = np.linalg.norm(x[:, :, None, :, None] - x[:, None, :, None, :], axis=-1)
        return dd

    def width(x):
        palm = x[:, :, [0, 5, 9, 13, 17]]
        return np.sqrt((((palm - palm.mean(2, keepdims=True)) ** 2).sum(-1)).mean(2))

    for h1, h2 in [(0, 1), (0, 0), (1, 1)]:
        ii = m["aux_id"]
        x = a["uv"]
        y = b["uv"][ii]
        p = pairs(x)[:, h1, h2] / (0.5 * (width(x)[:, h1] + width(x)[:, h2])).clip(10)[:, None, None]
        q = pairs(y)[:, h1, h2] / (0.5 * (width(y)[:, h1] + width(y)[:, h2])).clip(10)[:, None, None]
        z = pairs(f["camera"])[:, h1, h2]
        for l, r in np.ndindex(5, 5):
            if h1 == h2 and l >= r:
                continue
            active = (
                (p[:, l, r] < 0.60)
                & (q[:, l, r] < 0.62)
                & m["common"]
                & f["valid"][:, h1]
                & f["valid"][:, h2]
                & (z[:, l, r] < 10)
            )
            if active.sum() < 4:
                continue
            print(
                str(h1) + str(h2),
                l,
                r,
                int(active.sum()),
                np.round(np.median(np.stack([p[:, l, r], q[:, l, r], z[:, l, r]], 1)[active], 0), 2),
                np.flatnonzero(np.diff(np.r_[0, active, 0])).reshape(-1, 2).tolist()[:6],
            )
    for i in range(621, 653, 2):
        print(
            i,
            "norm A/B",
            *(
                (np.linalg.norm(t[0, [4, 8]] - t[1, [4, 8]], axis=-1) / np.mean(width(t[None])))
                .round(2)
                .tolist()
                for t in [a["uv"][i], b["uv"][m["aux_id"][i]]]
            ),
        )
