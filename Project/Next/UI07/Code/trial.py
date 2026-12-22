"""Quick iteration on the locked, per-camera measurements; production test is always a fresh job."""

from inspect_take import D, P, np, inputs, Path, os
from UI07.fit import bundle, constrain, preview_pose
import json


def run():
    dat, aux, a, b, m, f = inputs()
    ev = json.loads((D / "events.json").read_text())
    info = json.loads((P / "analysis.json").read_text())
    print("observations", len(ev), flush=True)
    x0 = f["camera"]
    adj, use = bundle(dat, a, aux, b, m, f, info)
    print("shape changes", use.sum((0, 1)), flush=True)
    x = constrain(adj, ev)
    usevalid = f["valid"]
    rr, ratio = preview_pose(
        x,
        ev,
        {},
        usevalid,
        usevalid & ~f["secondary"],
        np.array([1920, 1440]),
        1360,
        30,
        np.zeros_like(usevalid, dtype=float),
    )
    print("contour scale", ratio)
    y = rr["kps"][:, ::-1][:, :, np.argsort(np.r_[0, 5:21, 1:5])]
    old = np.load(Path(os.environ["OLD_OUT"]) / "RigTargets.npz")["cm"]
    np.savez_compressed(
        D / "trial.npz", camera=x, valid=usevalid, guide=adj, rig=y, ratio=ratio, changed=use
    )
    np.savez_compressed(D / "test_rig.npz", **rr)
    for k, z in enumerate([x0, x, old, y]):
        print(
            "wrist shift",
            np.max(np.abs((z[:, :, 0] - x0[:, :, 0] * (ratio if k == 3 else 1))[usevalid])),
        )
        print(
            "gap",
            np.percentile(
                np.linalg.norm(z[640:645, 0, 4:9:4] - z[640:645, 1, 4:9:4], axis=-1) * 10,
                [0, 50, 100],
                axis=0,
            ).round(1),
        )
    for i in [630, 635, 640, 644, 645, 649]:
        print(
            i,
            " ".join(
                str((np.linalg.norm(z[i, 0, 4:9:4] - z[i, 1, 4:9:4], axis=-1) * 10).round(1).tolist())
                for z in (x0, x, old, y)
            ),
        )
    print(
        "rig lengths",
        np.nanmax(
            abs(
                np.linalg.norm(np.diff(y[:, :, 1:].reshape(-1, 5, 4, 3), axis=2), axis=-1)
                - np.linalg.norm(np.diff(old[:, :, 1:].reshape(-1, 5, 4, 3), axis=2), axis=-1)
            )
        ),
    )


if __name__ == "__main__":
    run()
