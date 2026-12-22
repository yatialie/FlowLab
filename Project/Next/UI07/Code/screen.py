"""An isolated UE run for visual iteration. The final comparison uses complete, uncut replays."""

from inspect_take import D, np, Path, os, sys
from stream import pack
from live8 import perform
import subprocess as sp

out = Path(os.environ["OLD_OUT"])
file = D / "test_rig.npz"
rig = dict(np.load(file))
tag = sys.argv[1]
lo, hi = map(int, sys.argv[2:4])
folder = D / tag
folder.mkdir(exist_ok=False)
for k in ("P", "Q", "kps", "valid", "obs", "risk", "cuts"):
    rig[k] = rig[k][lo:hi]
raw = dict(np.load(out / "Hands.npz"))
a = {k: v[lo:hi] if v.ndim and len(v) == len(raw["valid"]) else v for k, v in raw.items()}
np.savez_compressed(folder / "Hands.npz", **a)
np.savez(folder / "delivery.npz", **rig)
pack(rig, folder / "Performance.ahp", False, folder / "animation.npz")
sp.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(out.parent / "constant.mp4"),
        "-ss",
        str(lo / 30),
        "-frames:v",
        str(hi - lo),
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-preset",
        "veryfast",
        "-crf",
        "15",
        str(folder / "rgb.mp4"),
    ],
    check=True,
)
perform(folder / "rgb.mp4", folder, folder, folder / "UE", folder, "Performance")
