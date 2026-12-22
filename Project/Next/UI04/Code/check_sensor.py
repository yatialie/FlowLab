"""No model needed. With two export directories, also verify real single-camera recordings."""

import io
import csv
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

from flask import Flask
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Desktop"))
from UI01 import jobs, install
from UI04 import sensor
from UI04.palm import calibrate

HEADERS = {"X-FlowLab-UI": "1"}


def archive(root="one/", missing=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in [
            "rgb.mp4",
            "camera_matrix.csv",
            "odometry.csv",
            "depth/000000.png",
            "confidence/000000.png",
        ]:
            if name != missing:
                z.writestr(root + name, b"test")
    buf.seek(0)
    return buf


class GuardTests(unittest.TestCase):
    def test_files(self):
        with zipfile.ZipFile(archive()) as z:
            self.assertEqual(sensor.entries(z)[0], "one/")
        for fake in [
            archive("../"),
            archive(missing="camera_matrix.csv"),
            archive(missing="depth/000000.png"),
        ]:
            with zipfile.ZipFile(fake) as z, self.assertRaises(ValueError):
                sensor.entries(z)

    def test_time(self):
        hz, idx, source, keep = sensor.timeline(np.array([0, 1, 2, 9, 10]) / 30)
        self.assertEqual(hz, 30)
        self.assertEqual(idx[source].tolist(), list(range(5)))
        self.assertFalse(keep[8])
        self.assertTrue(keep[5])
        self.assertEqual(sensor.timeline(np.array([0, 2, 3, 5, 7]) / 60)[0], 60)
        for times in [
            [0, 0, 0.035],
            [0, 0.035, 0.021],
            [0, 0.033, float("nan")],
            [0, 0.033, 0.066, 245],
        ]:
            with self.assertRaises(ValueError):
                sensor.timeline(np.array(times))

    def test_options(self):
        for p, ext in [("real", ".zip"), ("near", ".zip"), (None, ".zip"), ("lidar", ".mov")]:
            with self.assertRaises(ValueError):
                jobs.validate_source(p, ext)
        for choice in ("auto", "left", "right", "both"):
            cfg = jobs.options(
                dict(preset="lidar", quality="full", hand=choice, fov="500", stabilize="1")
            )
            self.assertEqual(cfg["hand"], choice)
            self.assertTrue(cfg["stabilize"])
            self.assertIsNone(cfg["fov"])
        with self.assertRaises(ValueError):
            jobs.options(dict(preset="lidar", quality="fast", hand="none"))

    def test_identity(self):
        n = 18
        pts = np.zeros((n, 2, 21, 3))
        pts[..., 2] = 45
        pts[8:, 0, :, 0] = 30
        obs = dict(uv=np.full((n, 2, 21, 2), 80.0), obs=np.ones((n, 2), bool), q=np.ones((n, 2)))
        valid = np.ones((n, 2), bool)
        od = dict(
            time=np.arange(n) / 30,
            width=256,
            height=192,
            center=np.zeros((n, 3)),
            R=np.tile(np.eye(3), (n, 1, 1)),
            depth=np.zeros((n, 192, 256), "u2"),
            conf=np.zeros((n, 192, 256), "u1"),
            missing=np.ones(n, bool),
        )
        for hand, expected in [("left", [8, 0]), ("right", [0, n]), ("both", [8, n])]:
            d = calibrate(od, obs, dict(valid=valid, xyz=pts), dict(hand=hand, stabilize=True))
            self.assertEqual(d["valid"].sum(0).tolist(), expected)
            self.assertFalse(d["depth_state"].any())
            np.testing.assert_allclose(d["camera"], d["world"])

    def test_bad_zip(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs, "HOME", Path(tmp)):
            app = Flask("zip-test")
            install(app)
            c = app.test_client()
            config = dict(preset="lidar", quality="full", mode="hands")
            for url in ("/hands/jobs", "/hands/ue/jobs"):
                self.assertEqual(
                    c.post(
                        url, data=dict(config, video=(io.BytesIO(b"x"), "bad.mp4")), headers=HEADERS
                    ).status_code,
                    400,
                )
                self.assertEqual(
                    c.post(url, data=dict(config, reuse="../../x"), headers=HEADERS).status_code, 404
                )
            r = c.post(
                "/hands/jobs",
                data=dict(config, video=(io.BytesIO(b"invalid"), "bad.zip")),
                headers=HEADERS,
            )
            self.assertEqual(r.status_code, 202)
            url = "/hands/jobs/" + r.json["id"]
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                data = c.get(url).json
                if data["status"] != "running":
                    break
                time.sleep(0.1)
            self.assertEqual(data["status"], "failed")
            self.assertIn("ZIP", data["message"])
            self.assertEqual(c.get(url + "/media/source").status_code, 404)
            self.assertFalse(list(Path(tmp).rglob("Sensor-*")))


def verify(out, reference=None):
    read = lambda key: json.loads((out / key).read_text(encoding="utf-8"))
    meta = read("summary.json")
    info = read("Sensor.json")
    n = info["samples"]
    frames = meta["frames"]
    with (
        np.load(out / "Capture.npz", allow_pickle=False) as raw,
        np.load(out / "Hands.npz", allow_pickle=False) as play,
    ):
        active = raw["valid"]
        w, c = raw["world_m"], raw["camera_m"]
        idx = raw["playback_index"]
        rate, scheduled, observed, usable = sensor.timeline(raw["time"])
        assert rate == meta["fps"] and len(idx) == frames and len(w) == n
        np.testing.assert_array_equal(scheduled, idx)
        assert np.all(np.isnan(w[~active])) and np.isfinite(w[active]).all()
        world = np.einsum("nij,nhkj->nhki", raw["R"], c) + raw["camera_center_m"][:, None, None, :]
        np.testing.assert_allclose(w, world, atol=1.0e-8)
        motion = c if info["mode"] == "跟随相机" else (w - raw["camera_center_m"][0]) @ raw["R"][0]
        np.testing.assert_array_equal(play["valid"], active[idx] & usable[:, None])
        np.testing.assert_array_equal(play["obs"], active[idx] & observed[:, None])
        np.testing.assert_allclose(play["xyz"][play["valid"]], motion[idx][play["valid"]], atol=1.0e-8)
        assert (
            int(play["obs"].sum())
            == int(active.sum())
            == sum(info[k] for k in ("rgb", "temporal", "measured"))
        )
        assert np.isfinite(raw["shift_mm"][active]).all()
        assert np.max(abs(raw["shift_mm"][active])) > 0
        with (out / "Timeline.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
            assert len(rows) == frames
            np.testing.assert_array_equal([int(x["sensor_frame"]) for x in rows], raw["frameId"][idx])
        for file in [out / "Depth.mp4", out.parent / "constant.mp4"]:
            assert int(sensor.probe(file)["nb_frames"]) == frames
        if reference and reference.exists():
            with np.load(reference, allow_pickle=False) as old:
                np.testing.assert_array_equal(old["valid"], active)
                delta = np.linalg.norm(old["world_m"][active] - w[active], axis=-1) * 1000
                print(
                    "Head03 comparison, median / P95 / max joint difference (mm)",
                    np.percentile(delta, [50, 95, 100]),
                    "depth label changes",
                    np.count_nonzero(old["depth_state"] != raw["depth_state"]),
                )
        print(
            "PASS",
            n,
            "sensor frames,",
            frames,
            "ticks,",
            info["mode"],
            "depth counts",
            info["measured"],
            info["temporal"],
            info["rgb"],
        )


if __name__ == "__main__":
    result = unittest.main(argv=[sys.argv[0]], exit=False, verbosity=2)
    if not result.result.wasSuccessful():
        raise SystemExit(1)
    for i, path in enumerate(sys.argv[1:]):
        reference = (
            ROOT / "Deliveries/NightShift-Head03/Cases" / ("Phone", "Cup")[i] / "tracked.npz"
            if len(sys.argv) == 3
            else None
        )
        verify(Path(path), reference)
