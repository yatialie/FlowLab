"""Create a standalone local review tied to this pre/post test, never a source of tracker inputs."""

import sys, json, csv, shutil
from pathlib import Path
from collections import defaultdict

D = Path(__file__).resolve().parents[1] / "Runs"
out, manny, dest = map(Path, sys.argv[1:4])
read = lambda path: json.loads(path.read_text(encoding="utf-8"))
s = read(D / "scores.json")["all"]
mesh = read(D / "mesh_full.json")
html = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
for k, v in {
    "OLD": f"{s['mean'][0]:.3f}",
    "NEW": f"{s['mean'][1]:.3f}",
    "GOOD": s["better"],
    "BAD": s["worse"],
    "GAIN": f"{-s['relativeChange']:.2f}",
}.items():
    html = html.replace("@" + k + "@", str(v))
for d, digit in [("T", "thumb"), ("I", "index")]:
    html = html.replace("@" + d + "N@", str(mesh["after"][digit]["n"]))
    for t, tag in [("O", "before"), ("T", "after")]:
        html = html.replace("@" + d + t + "@", f"{mesh[tag][digit]['medianSkin']:.2f}")


def data(tag):
    with (D / (tag + "-clearance.csv")).open(encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def digit(code):
    return ("左" if code[0] == "L" else "右") + "拇食中环小"[int(code[1])] + "指"


marks = defaultdict(list)
with (dest / "Gaps.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "frame",
            "first",
            "second",
            "evidence",
            "skin_before_mm",
            "skin_after_mm",
            "nails_included_before_mm",
            "nails_included_after_mm",
        ]
    )
    for a, b in zip(data("before"), data("after"), strict=True):
        keys = ["frame", "finger1", "finger2", "state"]
        assert all(a[k] == b[k] for k in keys)
        w.writerow(
            [
                *[a[k] for k in keys],
                a["skin_mm"],
                b["skin_mm"],
                a["including_nails_mm"],
                b["including_nails_mm"],
            ]
        )
        note = (
            digit(a["finger1"])
            + " · "
            + digit(a["finger2"])
            + (" 接触" if a["state"] == "contact" else " 接近")
        )
        marks[a["frame"]].append([note, round(float(a["skin_mm"]), 2), round(float(b["skin_mm"]), 2)])
html = html.replace("__DATA__", json.dumps(marks, ensure_ascii=False))
(dest / "Review.html").write_text(html, encoding="utf-8")
shutil.copyfile(out / "Fingertips.csv", dest / "Fingertips.csv")
shutil.copyfile(manny / "Compare.mp4", dest / "Manny.mp4")
