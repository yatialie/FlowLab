"""Guardrails and transport tests. No models or files from real users are needed for the unit cases."""

from pathlib import Path
import sys, io, json, tempfile, unittest
from unittest.mock import patch
from flask import Flask
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Desktop"))
from UI01 import install, jobs
import UI02
from UI06.sync import synchronize, UnsupportedPair
from UI06.worker import report

D = Path(__file__).resolve().parents[1] / "Runs"


class TestPair(unittest.TestCase):
    def test_pair_archive(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(jobs, "HOME", Path(tmp) / "Tasks"),
            patch.object(UI02, "HOME", Path(tmp) / "UE"),
            patch("threading.Thread.start"),
        ):

            def app():
                a = Flask("pair")
                install(a)
                return a.test_client()

            headers = {"X-FlowLab-UI": "1"}

            def payload(attach=True):
                d = dict(
                    preset="lidar", quality="full", mode="hands", video=(io.BytesIO(b"pk"), "phone.zip")
                )
                if attach:
                    d.update(secondary=(io.BytesIO(b"video"), "normal.MP4"), pair="1")
                return d

            for route in ("/hands/jobs", "/hands/ue/jobs"):
                r = app().post(route, data=payload(), headers=headers)
                self.assertEqual(r.status_code, 202)
                key = r.json["id"]
                root = (jobs.HOME if route == "/hands/jobs" else UI02.HOME) / key
                self.assertEqual((root / "secondary.mp4").read_bytes(), b"video")
                self.assertEqual((root / "input.zip").read_bytes(), b"pk")
                t = json.loads((root / "task.json").read_text())
                self.assertTrue(t["paired"])
                self.assertEqual(t["hand"], "both")
                for ext in (".exe", ".zip"):
                    d = payload()
                    d.update(secondary=(io.BytesIO(b"bad"), "no" + ext))
                    self.assertEqual(app().post(route, data=d, headers=headers).status_code, 400)
                self.assertEqual(
                    app().post(route, data=dict(payload(False), pair="1"), headers=headers).status_code,
                    400,
                )
                self.assertEqual(
                    app()
                    .post(
                        route,
                        data=dict(payload(), preset="real", video=(io.BytesIO(b"rgb"), "v.mp4")),
                        headers=headers,
                    )
                    .status_code,
                    400,
                )
                self.assertEqual(app().post(route, data=payload()).status_code, 403)
                self.assertEqual(
                    app().post(route, data=payload(False), headers=headers).status_code, 202
                )
                if route.endswith("/hands/jobs"):
                    t["status"] = "done"
                    (root / "task.json").write_text(json.dumps(t))
                    for reused in (False, True):
                        d = dict(
                            reuse=key,
                            pair=str(int(reused)),
                            quality="full",
                            preset="lidar",
                            mode="hands",
                            hand="both",
                        )
                        result = app().post("/hands/ue/jobs", data=d, headers=headers)
                        dest = UI02.HOME / result.json["id"]
                        self.assertEqual((dest / "secondary.mp4").exists(), reused)
                        self.assertEqual(
                            "solvedHand" in json.loads((dest / "task.json").read_text()), reused
                        )

    def test_clock(self):
        rng = np.random.default_rng(306)
        x = rng.normal(size=(420, 2, 21, 3))
        x[:, :, 5, 1] += 6
        x[:, :, 9, 1] += 8
        x[:, :, 17, 1] -= 5
        obs = lambda points: dict(
            x=points, q=np.ones(points.shape[:2]), obs=np.ones(points.shape[:2], bool)
        )
        ta = np.arange(len(x)) / 30
        y = x[45:380] @ np.diag([-1.0, 1.0, -1.0])
        tb = np.arange(len(y)) / 30
        j, common, s = synchronize(ta, obs(x), tb, obs(y))
        self.assertAlmostEqual(s["offset"], -1.5, delta=0.022)
        self.assertTrue(np.all(j[common] == np.flatnonzero(common) - 45))
        for bad in (y[::-1], np.repeat(y[:1], len(y), 0)):
            with self.assertRaises(UnsupportedPair):
                synchronize(ta, obs(x), tb, obs(bad))

    def test_reject(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "summary.json").write_text("{}")
            (out / "说明.md").write_text("单机", encoding="utf-8")
            valid = np.ones((3, 2), bool)
            primary = dict(valid=valid, camera=np.zeros((3, 2, 21, 3)), world=np.zeros((3, 2, 21, 3)))
            ids = np.arange(3)
            data = dict(index=ids, time=ids / 30, ids=ids, usable=ids >= 0, direct=ids >= 0, fps=30)
            report(data, out, primary, dict(enabled=False, reason="拒绝"), None, None)
            self.assertFalse((out / "Secondary.mp4").exists())
            self.assertFalse(json.loads((out / "summary.json").read_text())["pair"]["enabled"])
            self.assertNotIn("A+B", (out / "PairFrames.csv").read_text(encoding="utf-8-sig"))

    @unittest.skipUnless((D / "B/obs.npz").exists(), "requires two source recordings")
    def test_same_person_reversed(self):
        load = lambda f: dict(np.load(D / f, allow_pickle=False))
        ta = load("A/data.npz")["time"]
        tb = load("B/data.npz")["time"]
        a = load("A/obs.npz")
        b = load("B/obs.npz")
        with self.assertRaises(UnsupportedPair):
            synchronize(ta, a, tb, {k: b[k][::-1] for k in ["x", "obs", "q"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
