"""Contact regression and interaction guardrails. Uses local files only for optional replay checks."""

import json, sys, unittest, csv
from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(R / "Tools/Desktop"), str(R / "Hands/AutoHands8/Tools")]
from UI07.evidence import silhouette, candidates
from UI07.fit import constrain


class Cases(unittest.TestCase):
    def test_gap(self):
        # One pair of opposing silhouettes at three distances, with different foreground tones.
        uv = np.full((2, 21, 2), 90.0)
        uv[:, 3] = [[45, 90], [135, 90]]
        for tone in ((100, 157, 217), (55, 83, 108)):
            for gap in [0, 6, 12]:
                im = np.full((180, 180, 3), 18, np.uint8)
                im[76:105, 15 : 90 - gap // 2] = tone
                im[76:105, 90 + gap // 2 : 165] = tone
                got = silhouette(im, uv, 0, 0, 1, 0, 52)
                self.assertIsNotNone(got)
                self.assertAlmostEqual(got, gap, delta=1.3)
        self.assertIsNone(silhouette(np.full_like(im, 93), uv, 0, 0, 1, 0, 52))

    def test_gates(self):
        n = 20
        uv = np.full((n, 2, 21, 2), 80.0)
        uv[:, :, 5] = [40, 80]
        uv[:, :, 17] = [126, 80]
        uv[:, :, 3] = [[42, 80], [118, 80]]
        uv[:, :, 4] = [[79, 80], [81, 80]]
        obs = dict(uv=uv, obs=np.ones((n, 2), bool), q=np.ones((n, 2)))
        mask = np.ones((n, 2), bool)
        m = dict(eligible=mask, resumed=~mask, common=np.ones(n, bool), aux_id=np.arange(n))
        z = dict(camera=np.zeros((n, 2, 21, 3)), secondary=~mask, valid=mask)

        def choose():
            return candidates(dict(time=np.arange(n) / 30), obs, obs, m, z)

        def exists():
            return any(r[1:5] == (0, 0, 1, 0) for r in choose())

        self.assertTrue(exists())
        m["common"][:] = False
        self.assertFalse(exists())
        m["common"][:2] = True
        self.assertFalse(exists())
        m["common"][:] = True
        obs["obs"][:, 1] = False
        self.assertFalse(exists())
        obs["obs"][:, 1] = True
        z["camera"][:, 1, :, 2] = 25.0
        self.assertFalse(exists())
        z["camera"][:, 1, :, 2] = 0.0
        z["secondary"][:, 1] = True
        self.assertFalse(exists())
        z["secondary"][:, 1] = False
        m["eligible"][:, 1] = False
        self.assertFalse(exists())

    def test_no_contact(self):
        pts = np.random.default_rng(8).normal(size=(7, 2, 21, 3))
        np.testing.assert_array_equal(constrain(pts, []), pts)


def completed(old, new):
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))
    meta = read(new / "summary.json")
    assert meta["pair"]["refinement"]["touchFrames"] > 0
    assert (old / "Performance.ahp").read_bytes() != (new / "Performance.ahp").read_bytes()
    for name in ("Hands.npz", "Capture.npz", "RigTargets.npz"):
        with np.load(old / name, allow_pickle=False) as a, np.load(new / name, allow_pickle=False) as b:
            if name == "Capture.npz":
                for key in (
                    "valid",
                    "time",
                    "frameId",
                    "K",
                    "R",
                    "camera_center_m",
                    "depth_state",
                    "wrist_inferred",
                    "playback_index",
                ):
                    np.testing.assert_array_equal(a[key], b[key])
                for key in ["camera_m", "world_m"]:
                    np.testing.assert_allclose(a[key][:, :, 0], b[key][:, :, 0], atol=1.0e-6)
                assert np.isnan(b["camera_m"][~b["valid"]]).all()
                np.testing.assert_allclose(
                    np.einsum("nij,nhkj->nhki", b["R"], b["camera_m"])
                    + b["camera_center_m"][:, None, None],
                    b["world_m"],
                    atol=1.0e-7,
                )
                assert np.isfinite(b["camera_m"][b["valid"]]).all()
            elif name == "Hands.npz":
                for k in ("valid", "obs", "secondary"):
                    np.testing.assert_array_equal(a[k], b[k])
            else:

                def lengths(t):
                    return np.linalg.norm(np.diff(t[:, :, 1:].reshape(-1, 5, 4, 3), axis=2), axis=-1)

                np.testing.assert_allclose(lengths(a["cm"]), lengths(b["cm"]), atol=1.0e-6)

    def rows(out):
        return list(csv.DictReader((out / "PairFrames.csv").open(encoding="utf-8-sig")))

    pre, post = rows(old), rows(new)
    assert len(pre) == len(post) == meta["frames"]
    for u, v in zip(pre, post):
        for k in ("primary_frame", "aux_frame", "sensor_s", "aux_s"):
            assert u[k] == v[k]
    assert (
        read(new / "Performance-sync.json")["blackFrames"] == 0
        and read(new / "Performance-sync.json")["fullDecode"]
    )
    print(
        "PASS identical clocks, masks, measured wrists, poses in world coordinates, bone lengths and complete UE output."
    )


if __name__ == "__main__":
    res = unittest.main(argv=sys.argv[:1], exit=False, verbosity=2)
    if not res.result.wasSuccessful():
        raise SystemExit(1)
    if len(sys.argv) == 3:
        completed(Path(sys.argv[1]), Path(sys.argv[2]))
