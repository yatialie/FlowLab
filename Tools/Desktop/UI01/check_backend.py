"""UI01 regression: verify local exports and job isolation without starting inference."""
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import flask
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from UI01 import install, jobs, preview_mesh


class DesktopTests(unittest.TestCase):
    def setUp(self):
        app = flask.Flask("UI01_checks")
        install(app)
        self.client = app.test_client()

    def test_export_integrity(self):
        rows = self.client.get("/hands/jobs").get_json()
        count = 0
        for row in rows:
            if row["status"] != "done":
                continue
            root = "/hands/jobs/" + row["id"]
            data = self.client.get(root).get_json()
            frames = data["frames"]
            take = jobs.Take(row["id"])
            with take.file("motion").open("rb") as src:
                magic, version, n, bones, fps = struct.unpack("<4siiif", src.read(20))
            self.assertEqual((magic, version, n, bones), (b"AHP1", 1, frames, 66))
            self.assertAlmostEqual(fps, data["fps"], places=3)
            self.assertEqual(take.file("motion").stat().st_size, 32 + 32*bones + 4*n*(1+7*bones))
            response = self.client.get(root + "/points")
            xy = np.frombuffer(response.data, dtype="<f4").reshape(frames, 2, 21, 2)
            with np.load(take.file("npz"), allow_pickle=False) as raw:
                valid = raw["valid"]
                observed = raw["obs"]
                for j, hand in enumerate("LR"):
                    expected = np.where(valid[:, j], np.where(observed[:, j], 1, 2), 0)
                    actual = np.array(list(data["tracks"][hand]), dtype=int)
                    np.testing.assert_array_equal(actual, expected)
                    badges = np.array(list(data["states"][hand]), dtype=int)
                    np.testing.assert_array_equal(np.isin(badges, [0, 6]), ~valid[:, j])
                self.assertTrue(np.isnan(xy[~valid]).all())
                np.testing.assert_allclose(xy[valid], raw["uv"][valid] / raw["size"], atol=.00001)
            if "compare" in data["files"]:
                sync = jobs.load(take.export / "Performance-sync.json")
                self.assertTrue(sync["fullDecode"])
                self.assertEqual(sync["total"], frames)
                self.assertEqual(sync["blackFrames"], 0)
            count += 1
        self.assertGreater(count, 0)
        print("Verified completed hand tasks:", count)

    def test_rig(self):
        count, bones, skin, nails = struct.unpack("<4I", preview_mesh()[:16])
        self.assertEqual(bones, 33)
        self.assertTrue(count > 0 and skin > 0 and nails > 0)

    def test_local_api_and_validation(self):
        self.assertEqual(self.client.get("/hands/jobs", headers={"Origin": "https://example.org"}).status_code, 403)
        self.assertEqual(self.client.post("/hands/jobs").status_code, 403)
        self.assertEqual(self.client.get("/hands/jobs/bogus/media/track").status_code, 404)
        for value in ("NaN", "156", "-7", "abc"):
            with self.assertRaises(ValueError):
                jobs.options(dict(fov=value, quality="fast", preset="real"))
        self.assertTrue(jobs.options(dict(quality="full", preset="near"))["blend"])
        self.assertFalse(jobs.options(dict(quality="fast", preset="real"))["blend"])

    def test_upload_and_stop_scope(self):
        # Hold the worker at the dispatch boundary. Cancellation cannot reach
        # another history entry and never starts taskkill for an unstarted job.
        clip = jobs.HANDS / "Tests/Outlast-Smoke.mp4"
        with tempfile.TemporaryDirectory(dir=jobs.HOME.parent) as folder, \
                patch.object(jobs, "HOME", Path(folder)), patch("threading.Thread.start"):
            client = self.client
            headers = {"X-FlowLab-UI": "1"}
            inputs = dict(preset="real", quality="fast", fov="110", movie="0", blend="0",
                          video=(io.BytesIO(clip.read_bytes()), "试用 样片.mp4"))
            result = client.post("/hands/jobs", data=inputs, headers=headers)
            self.assertEqual(result.status_code, 202)
            key = result.json["id"]
            self.assertEqual((Path(folder)/key/"input.mp4").read_bytes(), clip.read_bytes())
            state = client.get("/hands/jobs/" + key).json
            self.assertEqual((state["preset"], state["quality"], state["fov"]), ("real","fast",110.0))
            self.assertEqual(client.post("/hands/jobs/other/stop", headers=headers).status_code, 400)
            self.assertEqual(client.post("/hands/jobs/" + key + "/stop", headers=headers).status_code, 200)
            self.assertEqual(client.get("/hands/jobs/" + key).json["status"], "stopping")


if __name__ == "__main__":
    unittest.main(verbosity=2)
