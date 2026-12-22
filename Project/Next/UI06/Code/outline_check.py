"""Independent sparse human-read screen positions. Optional audit omitted when annotations are absent."""

from assess import P, openz, project, rot, norm, TIPS
import json, numpy as np
from scipy.optimize import linear_sum_assignment

points = json.loads((P / "outline.json").read_text())
d = openz("A/data")
s = openz("mapping")
mono = openz("mono")
f = openz("fusion")
info = json.loads((P / "analysis.json").read_text())
K = openz("B/data")["K"][s["aux_id"]]
K[:, 0, 0] = K[:, 1, 1] = info["geo"]["focal"]


def project_views(p):
    return (
        project(p, d["K"]),
        project(rot(p - s["center"][:, None, None], s["rot"]), K) + s["drift_px"][:, None, None],
    )


a, b = project_views(mono["camera"]), project_views(f["camera"])


def match(x, y):
    cost = norm(x[:, None] - y[None])
    i, j = linear_sum_assignment(cost)
    return cost[i, j]


result = []
for tag, both in points.items():
    k = int(tag)
    for r, tips in enumerate(both):
        v, h = divmod(r, 2)
        z = np.array(tips)
        z = (z + [160, 190]) * 2 if v == 0 else z + [320, 175]
        before = match(z, a[v][k, h, TIPS])
        after = match(z, b[v][k, h, TIPS])
        result.extend(
            [
                [v, k, h, float(x), float(y), bool(mono["valid"][k, h]), bool(f["valid"][k, h])]
                for x, y in zip(before, after)
            ]
        )
out = np.array(result)
score = {}
for v in range(2):
    q = out[(out[:, 0] == v) & (out[:, 5] == 1) & (out[:, 6] == 1)]
    e = q[:, 3:5]
    score["AB"[v]] = dict(
        n=len(e),
        avg=e.mean(0).tolist(),
        median=np.median(e, axis=0).tolist(),
        p90=np.percentile(e, 90, axis=0).tolist(),
    )
    print("AB"[v], score["AB"[v]])
print("samples", len(out), out[:, 5:].sum(0))
score["samples"] = len(out)
score["outputs"] = out[:, 5:].sum(0).tolist()
(P / "outline-result.json").write_text(json.dumps(score, indent=2))
