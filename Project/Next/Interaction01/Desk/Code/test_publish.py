"""No production jobs or source footage. All clips are locally generated test patterns."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

import publish
from publish import catalog


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def skeleton(frames, rate):
    parts = ["wrist", "forearm"] + [f"{finger}0{i}" for finger in ("Index", "Middle", "Ring", "Little", "Thumb")
                                    for i in (1, 2, 3)]
    names = [part + side for side in ("_R", "_L") for part in parts + [f"bone{i}" for i in range(16)]]
    header = struct.pack("<4sIIIf12x", b"AHP1", 1, frames, 66, rate)
    bones = b"".join(struct.pack("32s", n.encode()) for n in names)
    return header + bones + (bytes(4) + struct.pack("<7f", 0, 0, 0, 0, 0, 0, 1)*66)*frames


class PublishedJobs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("ffmpeg"):
            raise RuntimeError("本机合成测试需要已有 ffmpeg")
        test = publish.ROOT / publish.DESK / "Test"
        if test.resolve() != test:
            raise RuntimeError("测试根目录存在重定向")
        test.mkdir(parents=True, exist_ok=True)
        cls.tmp = tempfile.TemporaryDirectory(prefix="Release-", dir=test)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.base = Path(cls.tmp.name)

        def clip(name, frames, rate, color, size, *options):
            target = cls.base / (name + ".mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-n", "-nostdin", "-f", "lavfi", "-i",
                            f"color=c={color}:r={rate}:s={size}", "-frames:v", str(frames),
                            "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart", *options, str(target)], check=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return target.read_bytes()

        cls.primary = clip("first", 11, "30000/1001", "red", "160x120")
        cls.second = clip("second", 11, "30000/1001", "green", "192x108")
        cls.replay = clip("replay", 11, "30000/1001", "blue", "176x144")
        cls.separate = clip("demo", 7, 25, "black", "128x96")
        cls.shifted = clip("late", 11, "30000/1001", "yellow", "160x120", "-output_ts_offset", "1")

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(dir=self.base))
        self.key = uuid.uuid4().hex
        self.desk = self.root / publish.DESK
        self.source = self.desk / "Fixtures"
        self.source.mkdir(parents=True)
        self.config = self.desk / (self.key + ".json")
        self.destination = self.root / catalog.INTERACTION_HOME / self.key
        self.workflow = self.root / "Results/UI09/Test/Endpoint"
        env = patch.dict(os.environ, FLOWLAB_WORKFLOW_DIR=str(self.workflow))
        env.start()
        self.addCleanup(env.stop)

    def configure(self, streams, **fields):
        files = {}
        for i, (slot, blob) in enumerate(streams.items()):
            original = self.source / ("nonpublic-name-" + str(i) + Path(slot).suffix)
            original.write_bytes(blob)
            files[slot] = dict(sha256=hashlib.sha256(blob).hexdigest(), **{
                "from": original.relative_to(self.root/publish.HOME).as_posix()})
        data = dict(schema=catalog.INTERACTION_SCHEMA, id=self.key, status="review", mode="hands", files=files)
        data.update(fields)
        self.config.write_bytes(encoded(data))
        return data

    def test_preview_publish_and_immutable_id(self):
        data = self.configure({"input.mp4": self.primary, "input2.mp4": self.second,
                               "UE.mp4": self.replay, "Performance.ahp": skeleton(11, 30000/1001),
                               "review.json": encoded({"summary": "复查腕部", "observed": 10}),
                               "reference.mp4": self.separate},
                              label="双机 · 公开对照", issues=[{"frame": 10, "title": "原片末帧"},
                                      {"frame": 6, "group": "reference", "title": "参考末帧"}])
        self.assertFalse(publish.publish(self.root, self.key)["published"])
        self.assertFalse(self.destination.exists())
        result = publish.publish(self.root, self.key, apply=True)
        self.assertTrue(result["published"])
        stored = (self.destination / "manifest.json").read_bytes()
        self.assertNotIn(b"nonpublic-name", stored)
        self.assertNotIn(b'"from"', stored)
        self.assertEqual(encoded(data), self.config.read_bytes())
        job, = catalog.collect(self.root)["jobs"]
        self.assertEqual(job["id"], result["jobId"])
        self.assertEqual(job["statusLabel"], "待核")
        self.assertIn("公开对照", job["title"])
        self.assertIn("公开对照", job["evidence"][0]["groupTitle"])
        self.assertTrue(all(e["reference"] for e in job["evidence"]))
        self.assertEqual([e["kind"] for e in job["evidence"][:4]], ["source", "source", "skeleton", "ue"])
        self.assertNotEqual(job["issues"][0]["group"], job["issues"][1]["group"])
        self.assertAlmostEqual(job["issues"][0]["seconds"], 10*1001/30000)
        self.assertAlmostEqual(job["issues"][1]["seconds"], 6/25)
        with self.assertRaises(ValueError):
            publish.publish(self.root, self.key, apply=True)
        self.assertEqual(stored, (self.destination / "manifest.json").read_bytes())

    def test_single_camera_partial_and_failed_reports(self):
        self.configure({"input.mp4": self.separate, "Performance.ahp": skeleton(7, 25)},
                       status="partial", note="只生成手部骨骼，未回放。")
        publish.publish(self.root, self.key, apply=True)
        job, = catalog.collect(self.root)["jobs"]
        self.assertIn("单机", job["title"])
        self.assertEqual(job["statusLabel"], "局部结果")
        self.assertEqual(job["evidence"][0]["note"], "只生成手部骨骼，未回放。")
        self.assertEqual([e["kind"] for e in job["evidence"]], ["source", "skeleton"])
        for i, status in enumerate(("failed", "reference", "running")):
            key = uuid.uuid4().hex
            data = self.configure({"review.md": "保留失败原因。".encode()}, id=key, status=status)
            (self.desk / (key+".json")).write_bytes(encoded(data))
            publish.publish(self.root, key, apply=True)
        state = catalog.collect(self.root)
        self.assertEqual(len(state["jobs"]), 4)
        self.assertFalse(state["requirements"])
        self.assertEqual({j["statusLabel"] for j in state["jobs"]}, {"失败", "局部结果", "只读参考", "进行中"})

    def test_bad_clock_header_and_unsafe_text_are_rejected_before_release(self):
        cases = [
            ({"input.mp4": b"not a movie"}, {}),
            ({"input.mp4": self.primary[:-12]}, {}),
            ({"input.mp4": self.shifted}, {}),
            ({"input2.mp4": self.second}, {}),
            ({"input.mp4": self.primary, "input2.mp4": self.separate}, {}),
            ({"input.mp4": self.primary, "UE.mp4": self.primary}, {}),
            ({"input.mp4": self.primary, "Performance.ahp": skeleton(11, 25)}, {}),
            ({"input.mp4": self.primary, "Performance.ahp": skeleton(10, 30000/1001)}, {}),
            ({"Performance.ahp": skeleton(7, 25)[:-1]}, {}),
            ({"Performance.ahp": skeleton(7, 25).replace(b"wrist_R", b"wrist_L")}, {}),
            ({"input.mp4": self.separate}, {"issues": [dict(title="越界", frame=7)]}),
            ({"review.md": b"[x](file:///secret)"}, {}),
            ({"review.json": b'{"sourcePath":"secret"}'}, {}),
            ({"review.json": b'{"key":"x","key":"y"}'}, {}),
            ({"review.md": b"test"}, {"status": "done"}),
            ({"review.md": b"test"}, {"url": "http://invalid/"}),
            ({"review.md": b"test"}, {"note": "X:\\internal\\name.mp4"}),
            ({"review.md": b"test"}, {"progress": -1}),
            ({"run.cmd": b"invalid"}, {}),
        ]
        for i, (streams, fields) in enumerate(cases):
            with self.subTest(case=i):
                self.configure(streams, **fields)
                with self.assertRaises((ValueError, struct.error, IndexError)):
                    publish.publish(self.root, self.key, apply=True)
                self.assertFalse(self.destination.exists())

    def test_restricted_sources_are_rejected_before_lookup(self):
        data = self.configure({"input.mp4": self.separate})
        for path in ("Private/x.mp4", "team/bLiNd/x.mp4", "Intake/x.mp4", "team/Source/x.mp4",
                     "../other.mp4", "folder/../x.mp4", "C:/Data/x.mp4", "//server/file.mp4",
                     "team/x.mp4:extra.mp4", "team/PRIVAT~1/x.mp4", "team/x.mp4.", "team/NUL.mp4",
                     "team/hidden.cmd", "team\\x.mp4", "Published/example/input.mp4"):
            with self.subTest(path=path):
                data["files"]["input.mp4"]["from"] = path
                self.config.write_bytes(encoded(data))
                with patch.object(catalog, "interaction_asset", side_effect=AssertionError("读取了受限来源")):
                    with self.assertRaises(ValueError):
                        publish.publish(self.root, self.key, apply=True)

    def test_digest_and_hardlink(self):
        data = self.configure({"review.md": b"review"})
        original = self.root / publish.HOME / data["files"]["review.md"]["from"]
        original.write_bytes(b"alterd")
        with self.assertRaises(ValueError):
            publish.publish(self.root, self.key, apply=True)
        original.write_bytes(b"review")
        os.link(original, self.source/"copy.md")
        with self.assertRaises(ValueError):
            publish.publish(self.root, self.key, apply=True)
        self.assertFalse(self.destination.exists())

    def test_real_link_api_does_not_authorize_test_as_production(self):
        from flask import Flask
        sys.path.insert(0, str(publish.ROOT / "Tools/Desktop"))
        import UI09
        self.configure({"input.mp4": self.primary, "UE.mp4": self.replay,
                        "Performance.ahp": skeleton(11, 30000/1001)}, status="reference",
                       issues=[dict(frame=3, title="待复查")])
        publish.publish(self.root, self.key, apply=True)
        app = Flask("desk-isolation")
        with patch.object(UI09, "ROOT", self.root):
            UI09.install(app)
        client = app.test_client()
        state = client.get("/workflow/api/state").get_json()
        job, = state["jobs"]
        self.assertFalse(state["requirements"])
        self.assertNotIn("nonpublic-name", str(state))
        self.assertNotIn("path", job["evidence"][0])
        with client.get(job["evidence"][0]["url"], headers={"Range":"bytes=0-15"}) as res:
            self.assertEqual(res.status_code, 206)
            self.assertEqual(res.data[4:8], b"ftyp")

        def change(op, **fields):
            nonlocal state
            result = client.post("/workflow/api/update", headers={"X-FlowLab-UI":"1"},
                                 json=dict(op=op, revision=state["revision"], **fields))
            if result.status_code == 200:
                state = result.get_json()
            return result.status_code

        self.assertEqual(change("createRequirement", project="临时", title="隔离", actions=["测试"]), 200)
        def current():
            return state["requirements"][0]["actions"][0]
        aid = current()["id"]
        self.assertEqual(change("linkJob", actionId=aid, jobId=job["id"]), 200)
        self.assertEqual(current()["issues"][0]["jobId"], job["id"])
        self.assertTrue(all(e["reference"] and e["jobId"] == job["id"] for e in current()["evidence"]))
        self.assertNotEqual(current()["acceptance"], "已通过")
        self.assertEqual(change("updateAction", actionId=aid, patch={"status":"已完成"}), 200)
        for step in current()["steps"]:
            self.assertEqual(change("updateStep", actionId=aid, stepId=step["id"],
                                    patch=dict(status="已完成", acceptance="已通过")), 200)
        self.assertEqual(change("accept", actionId=aid, note="应被拒绝"), 400)
        self.assertEqual(change("unlinkJob", actionId=aid, jobId=job["id"]), 200)
        self.assertFalse(current()["evidence"] or current()["issues"])
        self.assertTrue((self.workflow/"state.json").is_file())


if __name__ == "__main__":
    unittest.main()
