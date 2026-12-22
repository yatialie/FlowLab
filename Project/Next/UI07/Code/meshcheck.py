"""Compare actual game readback with the frozen mesh and run triangle intersection checks."""

from inspect_take import D, Path, sys, os, np
from stream import Y, resolve, Rot
from UI07.surface_fit import transforms, clearance
import json
from skincheck import run as intersections, mtx, pairs0


def read(out):
    m = np.fromfile(out / "UE-pose.bin", dtype=np.dtype([("frame", "<i4"), ("poses", "<f4", (66, 7))]))
    assert np.array_equal(m["frame"], np.arange(len(m)))
    a = m["poses"]
    p = a[:, :, :3] @ Y
    q = Y @ Rot.from_quat(a[:, :, 3:].reshape(-1, 4)).as_matrix().reshape(len(a), -1, 3, 3) @ Y
    return p, q, np.load(out / "Hands.npz")["valid"][:, ::-1]


def bench(tag, events, stream, full):
    p, q, valid = stream
    mat = transforms(p, q)
    dist, _ = clearance(mat, events)
    soft, _ = clearance(mat, events, False)
    if full:
        import csv

        with (D / (tag + "-clearance.csv")).open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["frame", "finger1", "finger2", "state", "skin_mm", "including_nails_mm"])
            for e, sv, nv in zip(events, soft, dist):
                writer.writerow(
                    [
                        e["t"],
                        "LR"[e["h"]] + str(e["u"]),
                        "LR"[e["k"]] + str(e["v"]),
                        "contact" if e["closed"] else "approach",
                        round(sv * 10, 5),
                        round(nv * 10, 5),
                    ]
                )
    report = {}
    labels = np.array(
        [
            e["u"] if e["u"] == e["v"] and e["h"] != e["k"] else 5 if e["h"] == e["k"] else 6
            for e in events
        ]
    )
    close = np.array([e["closed"] for e in events])
    for j, kind in [(0, "thumb"), (1, "index"), (5, "pinch"), (6, "other")]:
        ix = (labels == j) & close
        if not ix.any():
            continue
        gap = dist[ix] * 10
        report[kind] = dict(
            n=len(gap),
            median=float(np.median(gap)),
            max=float(np.max(gap)),
            min=float(np.min(gap)),
            medianSkin=float(np.median(soft[ix]) * 10),
        )
        print(
            tag,
            kind,
            len(gap),
            np.round(np.percentile(gap, [0, 50, 100]), 2),
            round(np.median(soft[ix]) * 10, 2),
        )
    for i in [630, 632, 636, 640, 642, 644, 648]:
        print(
            tag,
            i,
            [
                (e["u"], round(d * 10, 2))
                for e, d in zip(events, dist)
                if e["t"] == i and e["h"] != e["k"]
            ],
        )
    if full:
        idx = np.arange(len(p))
    else:
        idx = np.unique([e["t"] for e in events])
    z = intersections(mtx(p[idx], q[idx]), np.ascontiguousarray(valid[idx]), 3)
    count = z[:, :, 0]
    cross = count[:, 56:]
    details = {}
    for digit in [0, 1]:
        u = (digit + 4) % 5
        pair = np.where((pairs0 == [0, u, 1, u]).all(1))[0][0]
        ids = [e["t"] for e in events if e["u"] == e["v"] == digit and e["h"] != e["k"]]
        details[str(digit)] = int(np.sum(count[np.isin(idx, ids), pair] > 0))
    report["collisions"] = dict(
        allFrames=len(idx),
        any=int((count.max(1) > 0).sum()),
        cross=int((cross.max(1) > 0).sum()),
        maxCross=int(cross.max()),
        selected=details,
    )
    print(tag, report["collisions"])
    return report


if __name__ == "__main__":
    old = Path(os.environ["OLD_OUT"])
    full = len(sys.argv) > 1
    if full:
        events = json.loads((Path(sys.argv[1]) / "Fingertips.json").read_text(encoding="utf-8"))[
            "events"
        ]
        after = read(Path(sys.argv[1]))
    else:
        events = json.loads((D / "events.json").read_text())
        r = dict(np.load(D / "test_rig.npz"))
        p, q, *_ = resolve(r)
        after = (p, q, r["valid"])
    report = {k: bench(k, events, b, full) for k, b in [("before", read(old)), ("after", after)]}
    (D / ("mesh_full.json" if full else "mesh_trial.json")).write_text(json.dumps(report, indent=2))
