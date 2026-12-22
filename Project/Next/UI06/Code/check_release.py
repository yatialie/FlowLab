"""Validate the actual desktop export against the two isolated hands runs on the same inputs."""

from pathlib import Path
import csv, sys, json, subprocess
import numpy as np

P = Path(__file__).resolve().parents[1] / "Runs"
out = Path(sys.argv[1])


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load(path):
    return dict(np.load(path, allow_pickle=False))


m = read(out / "summary.json")
p = read(out / "Pair.json")
assert p["enabled"]
x = load(out / "Capture.npz")
base = load(out / "Primary.npz")
play = load(out / "Hands.npz")
known = load(P / "fusion.npz")
a = load(P / "mono.npz")
np.testing.assert_array_equal(x["valid"], known["valid"])
np.testing.assert_array_equal(base["valid"], a["valid"])
active = x["valid"]
used = base["accepted"]
obs = play["obs"]
np.testing.assert_array_equal(x["wrist_inferred"], known["secondary"])
np.testing.assert_allclose(x["camera_m"][active] * 100, known["camera"][active], atol=1.0e-6)
np.testing.assert_allclose(x["world_m"][active] * 100, known["world"][active], atol=1.0e-6)
assert not (used & ~base["common"][:, None]).any()
assert not (base["valid"] & ~active).any()
np.testing.assert_equal(x["camera_m"][~used], base["camera_m"][~used])
np.testing.assert_allclose(
    x["camera_m"][:, :, 0][base["valid"]], base["camera_m"][:, :, 0][base["valid"]], atol=1.0e-8
)
with (out / "PairFrames.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == m["frames"]
for h, side in enumerate(("left", "right")):
    kinds = np.array([r[side] for r in rows])
    np.testing.assert_array_equal(kinds == "missing", ~play["valid"][:, h])
    np.testing.assert_array_equal(np.isin(kinds, ["A", "A+B", "A-verified-by-B"]), obs[:, h])
    assert (kinds == "B-inferred-wrist").sum() == p["inferred"][h]
    assert (kinds == "A-verified-by-B").sum() == p["resumed"][h]
    assert (kinds == "A+B").sum() == p["adjusted"][h]
for f in [
    out.parent / "constant.mp4",
    out / "Secondary.mp4",
    out / "Depth.mp4",
    out / "Performance-UE.mp4",
    out / "Performance-Compare.mp4",
]:
    meta = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=nb_frames,avg_frame_rate",
                "-of",
                "json",
                str(f),
            ]
        )
    )["streams"][0]
    assert int(meta["nb_frames"]) == m["frames"]
    print(f.name, meta["nb_frames"], meta["avg_frame_rate"])
summary = read(out / "Performance-sync.json")
assert summary["blackFrames"] == 0 and summary["fullDecode"]
print("PASS original A fallback, 3D/export, masks and clocks. Direct, estimated, missed")
print(obs.sum(0), (play["valid"] & ~obs).sum(0), (~play["valid"]).sum(0))
