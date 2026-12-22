"""Capture observations without UI caches. Only the two supplied inputs enter this stage."""

from pathlib import Path
import sys, subprocess, tempfile
import numpy as np

BASE = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(BASE / "Tools/Desktop"))
from UI04.sensor import read_archive
from UI01.jobs import CHILD_ENV


def run(z, m, out):
    a = out / "A"
    b = out / "B"
    a.mkdir(parents=True, exist_ok=True)
    b.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        dat = read_archive(z, Path(folder), print)
        vid = a / "phone.mp4"
        import shutil

        shutil.copyfile(dat["video"], vid)
        np.savez_compressed(a / "data.npz", **{k: v for k, v in dat.items() if k not in ("video",)})
        fov = float(np.degrees(2 * np.arctan(dat["width"] / 2 / np.median(dat["K"][:, 0, 0]))))
        print(dat["fps"], len(dat["time"]), len(dat["index"]), dat["recovered"], flush=True)
        for v, p, angle in [(vid, a, round(fov, 5)), (m, b, 65.0)]:
            for tag in ["ahead", "return"]:
                subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-u",
                        str(BASE / "Tools/Desktop/UI04/detect_local.py"),
                        str(v),
                        str(p),
                        tag,
                        str(angle),
                        "full",
                    ],
                    check=True,
                    cwd=BASE / "Hands/AutoHands8",
                    env=CHILD_ENV,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(__file__).resolve().parents[1] / "Runs")
