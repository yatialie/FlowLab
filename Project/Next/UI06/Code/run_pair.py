"""Isolated, repeatable pair experiment. Use fresh inputs via collect.py before --solve."""

from pathlib import Path
import sys, numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "Tools/Desktop"), str(ROOT / "Hands/AutoHands8/Tools")]
D = Path(__file__).resolve().parents[1] / "Runs"
from UI06.auxiliary import extract_aux, inspect
from UI06.fusion_pair import combine
from UI04.palm import calibrate
from UI02.stream import save


def load(f):
    return dict(np.load(f, allow_pickle=False))


def data_a():
    d = load(D / "A/data.npz")
    for k in ["samples", "width", "height", "fps", "recovered", "unsorted"]:
        d[k] = int(d[k])
    d["video"] = D / "A/phone.mp4"
    return d


def stats(obs, fit):
    print(
        "q",
        np.percentile(obs["q"], [5, 25, 50, 95], axis=0).round(3),
        "raw",
        obs["obs"].sum(0),
        "pass",
        (obs["q"] > 0.32).sum(0),
    )
    for k in range(0, len(obs["x"]), 90):
        print(
            k,
            *[
                (int((q > 0.32).sum()), *np.median(x[q > 0.32, 0], 0).round(1))
                if max(q) > 0.32
                else (0,)
                for x, q in zip(fit["xyz"][k : k + 90].transpose(1, 0, 2, 3), obs["q"][k : k + 90].T)
            ],
        )


def solve(data, label):
    from UI04.solver import fit

    folder = D / label
    if label == "A":
        from fusion import boundaries
        from UI04.observations import extract
        from UI06.foreground import select

        cuts = boundaries(data["video"], data["samples"])
        cuts[1:] |= np.diff(data["time"]) > 0.15
        obs = extract(folder, data["video"], data, cuts, selector=select)
        print("depth selection", data.get("separation"))
    else:
        obs = extract_aux(data, folder)
    np.savez_compressed(folder / "obs.npz", **obs)
    fitted = fit([obs])
    stats(obs, fitted)
    np.savez_compressed(folder / "fit.npz", **fitted)
    return obs, fitted


if __name__ == "__main__":
    options = dict(hand="both", stabilize=False)
    d = data_a()
    if "--solve" in sys.argv:
        a, af = solve(d, "A")
        bdata = inspect(Path(sys.argv[1]), D / "B")
        np.savez_compressed(D / "B/data.npz", **{k: v for k, v in bdata.items() if k != "video"})
        b, bf = solve(bdata, "B")
    else:
        a, af = [load(D / "A" / k) for k in ["obs.npz", "fit.npz"]]
        b, bdata = [load(D / "B" / k) for k in ["obs.npz", "data.npz"]]
    mono = calibrate(d, a, af, options)
    print("Primary", mono["valid"].sum(0), mono["stops"])
    np.savez_compressed(D / "mono.npz", **{k: v for k, v in mono.items() if k != "stops"})
    out, info, signals = combine(d, a, af, mono, bdata, b, options)
    print("Fused", info)
    save(D / "analysis.json", info)
    np.savez_compressed(D / "mapping.npz", **signals)
    np.savez_compressed(D / "fusion.npz", **{k: v for k, v in out.items() if k != "stops"})
