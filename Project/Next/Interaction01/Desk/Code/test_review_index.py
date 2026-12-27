"""Synthetic local-only navigation tests. Pass --browser to include a fresh Chrome profile."""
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

import review_index as index
import try_clip
import uuid


BROWSER = "--browser" in sys.argv
if BROWSER:
    sys.argv.remove("--browser")


class ReviewIndex(unittest.TestCase):
    def setUp(self):
        parent = index.ROOT / index.DESK / "Test"
        self.assertEqual(parent.resolve(), parent)
        parent.mkdir(parents=True, exist_ok=True)
        sandbox = tempfile.TemporaryDirectory(prefix="Index-", dir=parent)
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.config = self.root / index.DESK / "Indexes/demo.json"
        self.config.parent.mkdir(parents=True)
        self.target = self.root / index.OUTPUT

    def fixture(self, video=b"test-data-only"):
        def asset(path, data):
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
            return dict(path=path, sha256=hashlib.sha256(data).hexdigest())

        base = index.DELIVERY + "/虚构测试 动画"
        movie = asset("Results/Interaction01/Published/" + "f"*32 + "/input.mp4", video)
        second = asset(base + "/副机.mp4", video)
        review = asset(base + "/Review.html", b'<!doctype html><title>Review fixture</title><p>TEST ONLY</p>')
        play = asset(base + "/按键.mp4", video)
        report = asset(base + "/报告.md", b"Demo data, not a real release.")
        asset(try_clip.RUNTIME, b"@rem isolated fixture only")
        data = dict(version=1, fps=24, frames=7, status="partial", reasons=["diagnostic"],
                    rig=dict(ahp="Performance.ahp", space="world"),
                    object=dict(shape="box", size_cm=[2, 3, 4], color=[20, 80, 60],
                                pose=[[0, 0, 0, 0, 0, 0, 1]]*7, visible=[True]*7, owner=[None]+["R"]*5+[None]),
                    hands=dict(L=[False]*7, R=[True]*7), controls=dict(wait_frames=[3]))
        names = json.loads((index.ROOT/"Hands/AutoHands8/Assets/bones.json").read_text(encoding="utf-8-sig"))
        ahp = struct.pack("<4sIIIf12x", b"AHP1", 1, 7, len(names), 24)
        ahp += b"".join(struct.pack("32s", n.encode()) for n in names)
        ahp += (bytes(4) + struct.pack("<7f", 0, 0, 0, 0, 0, 0, 1)*len(names))*7
        batch = "Results/Interaction01/Runs/Fixture/"
        self.batch = self.root/batch
        clip = asset(batch+"transfer/clip.json", json.dumps(data).encode())
        hand = asset(batch+"transfer/Performance.ahp", ahp)
        check = dict(mode="controller", status="partial", source_frames=7, fps=24,
                     inputs={"clip.json": clip["sha256"], "Performance.ahp": hand["sha256"]},
                     controlled=dict(start_by_e="passed", midclip_continue="passed", held_continue="passed",
                                     wait_source_frames=[3], resumed=[3], midclip_frames=[3], owned_wait_frames=[3]),
                     sha256={"UE.mp4": play["sha256"]})
        proof = asset(batch+"play/verified.json", json.dumps(check).encode())
        trial = dict(job=uuid.uuid4().hex, path=clip["path"], sha256=clip["sha256"],
                     ahpSha256=hand["sha256"], verifiedSha256=proof["sha256"])

        def item(key, stage, action, prop, verdict, reason, **files):
            return dict(id=key, stage=stage, action=action, prop=prop, verdict=verdict, reason=reason, files=files)

        doc = dict(schema=index.SCHEMA, edition="隔离演示", note="全部为合成测试数据，仅供检查导航和布局。", items=[
            item("DEV-1", "开发", "旋转后归位", "双色积木", "局部失败", "握持稳定，翻面时右手腕突然加速，需要复查。",
                 input=movie, review=review, play=play, report=report),
            item("BASE-1", "前测", "伸手拿取", "木环", "未通过", "手部轨迹已导出，道具移动时刻无法确认。",
                 input=movie, report=report),
            item("DEV-2", "开发", "接近后取消", "金属拉环", "通过", "观察范围内未触发持有，道具保持原位。",
                 input=movie, input2=second, review=review, ue=play, report=report),
            item("DEV-3", "开发", "双手交接", "橙色圆筒", "待复验", "左右手交接发生遮挡，尚未确认松手时刻。",
                 review=review, input=movie, report=report),
            item("HOLD-1", "留出", "移动与放回", "折叠盒", "未测", "候选版本冻结后再安排复验。"),
        ])
        doc["items"][0]["trial"] = trial
        self.save(doc)
        return doc

    def save(self, doc):
        self.config.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf8")

    def test_preview_only_contains_local_navigation(self):
        doc = self.fixture()
        doc["items"][0]["reason"] = '需要核查 " <img src=x onerror=alert(1)>'
        self.save(doc)
        preview = index.generate(self.root, "demo")
        page = preview.read_text("utf8")
        self.assertFalse(self.target.exists())
        self.assertLess(page.index("BASE-1"), page.index("DEV-1"))
        self.assertIn("&lt;img", page)
        self.assertNotIn("<img", page)
        self.assertNotIn(str(self.root), page)
        self.assertNotIn("@@", page)
        self.assertNotRegex(page, r'href="[^"]+\.cmd"')
        self.assertNotIn("启动交互动画.cmd", page)
        self.assertIn("诊断 · 持握等待", page)
        self.assertFalse((self.root / try_clip.LOCATION).exists())

    def test_trial_is_pinned_and_partial_is_diagnostic(self):
        doc = self.fixture()
        index.generate(self.root, "demo", publish=True)
        command, = (self.root / try_clip.LOCATION).glob("*.cmd")
        self.assertIn("诊断-持握等待", command.name)
        text = command.read_bytes().decode("ascii")
        self.assertIn('call "Project\\Next\\Interaction01\\Runtime\\Play.cmd" '
                      '"Results\\Interaction01\\Runs\\Fixture\\transfer\\clip.json"', text)
        self.assertNotIn("%*", text)
        self.assertNotIn(str(self.root), text)
        row = doc["items"][0]
        spec = row["trial"]
        info = try_clip.inspect(index.catalog._Files(self.root), row)
        self.assertIn(info["pin"], text)
        try_clip.verify_entry(self.root, "demo", spec["job"], info["pin"])
        (self.batch/"transfer/Performance.ahp").write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            try_clip.verify_entry(self.root, "demo", spec["job"], info["pin"])

    def test_no_command_injection_and_no_cross_batch(self):
        doc = self.fixture()
        trial = doc["items"][0]["trial"]
        for path in ("../transfer/clip.json", "Results/Interaction01/Private/transfer/clip.json",
                     "Results/Interaction01/Test/../transfer/clip.json",
                     "Results/Interaction01/OK%COMSPEC%/transfer/clip.json",
                     "Results/Interaction01/A&echo/transfer/clip.json",
                     "Results/Interaction01/A!x!/transfer/clip.json",
                     "Results/Interaction01/CON/transfer/clip.json", 'x"\nstart'):
            with self.assertRaises(ValueError):
                try_clip.command("demo", dict(trial, path=path), "1"*64)
        for field in ("job", "sha256", "verifiedSha256", "ahpSha256"):
            with self.assertRaises(ValueError):
                try_clip.command("demo", {**trial, field: "a"*32+"&echo"}, "1"*64)
        with self.assertRaises(ValueError):
            try_clip.command("demo & exit", trial, "1"*64)
        doc["items"][0]["trial"]["verifiedSha256"] = "0"*64
        self.save(doc)
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo", publish=True)
        self.assertFalse(self.target.exists())
        self.assertFalse((self.root/try_clip.LOCATION).exists())

    def test_wait_requires_controller_proof_and_visible_owner(self):
        doc = self.fixture()
        row = doc["items"][0]
        clip = json.loads((self.batch/"transfer/clip.json").read_bytes())
        verify = json.loads((self.batch/"play/verified.json").read_bytes())
        self.assertEqual(try_clip._mode(clip, verify)[0], "持握等待")
        self.assertEqual(try_clip._mode(clip, None)[0], "续播未核")
        clip["object"]["owner"] = [None]*7
        with self.assertRaises(ValueError):
            try_clip._mode(clip, verify)
        verify["controlled"].update(held_continue="not_tested", owned_wait_frames=[])
        self.assertEqual(try_clip._mode(clip, verify)[0], "中途续播")
        clip["controls"]["wait_frames"] = []
        verify["controlled"].update(midclip_continue="not_tested", midclip_frames=[], wait_source_frames=[], resumed=[])
        self.assertEqual(try_clip._mode(clip, verify)[0], "按 E 播放")
        row["verdict"] = "通过"
        self.save(doc)
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo", publish=True)

    def test_variant_is_not_an_additional_sample(self):
        doc = self.fixture()
        doc["items"][0]["variantOf"] = "DEV-2"
        self.save(doc)
        html = index.generate(self.root, "demo").read_text("utf8")
        self.assertIn("版本对照 <b>1</b>", html)
        self.assertIn('data-toggle="DEV-2"', html)
        self.assertNotIn("局部失败 <b>1</b>", html)
        doc["items"][0]["variantOf"] = "BASE-1"
        self.save(doc)
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo")

    def test_whole_list_validation_precedes_media_access(self):
        doc = self.fixture()
        for path in ("Results/Interaction01/Private/a.mp4", "Results/Interaction01/bLiNd/x.mp4",
                     "Results/Interaction01/Other/Source/a.mp4", "Results/Interaction01/Intake/a.mp4",
                     "Results/Interaction01/../a.mp4", "Results/Interaction01/p/a.mp4:extra.mp4",
                     "Results/Interaction01/alias~1/a.mp4", "C:/user/a.mp4", "//host/a.mp4",
                     "https://example.invalid/a.mp4", index.DELIVERY + "/unrelated.cmd"):
            doc["items"][-1]["files"] = {"input": {"path": path, "sha256": "e"*64}}
            self.save(doc)
            with patch.object(index, "verify", side_effect=AssertionError("提前读取媒体")):
                with self.assertRaises(ValueError):
                    index.generate(self.root, "demo")

    def test_invalid_entries_missing_files_and_links(self):
        doc = self.fixture()
        last = doc["items"][-1]
        for override in (dict(verdict=""), dict(verdict="通过"), dict(reason=""), dict(stage="未知"),
                         dict(id="dev-1"), dict(files={"launcher": dict(
                             path=index.DELIVERY + "/启动交互动画.cmd", sha256="0"*64)})):
            doc["items"][-1] = dict(last, **override)
            self.save(doc)
            with self.assertRaises(ValueError):
                index.generate(self.root, "demo")
        doc["items"][-1] = last
        self.save(doc)
        movie = self.root / doc["items"][0]["files"]["input"]["path"]
        original = movie.read_bytes()
        movie.write_bytes(b"replaced")
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo")
        movie.write_bytes(original)
        os.link(movie, self.root/"other.mp4")
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo")
        self.assertFalse(self.target.exists())

    def test_release_is_pinned_and_does_not_replace_other_pages(self):
        doc = self.fixture()
        path = index.generate(self.root, "demo", publish=True)
        self.assertEqual(path, self.target)
        old = path.read_bytes()
        self.assertEqual(index.generate(self.root, "demo", publish=True), path)
        doc["edition"] = "再验证"
        self.save(doc)
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo", publish=True)
        self.assertEqual(path.read_bytes(), old)
        index.generate(self.root, "demo", publish=True, replace=hashlib.sha256(old).hexdigest())
        self.assertIn("再验证", path.read_text("utf8"))
        path.write_bytes(b"external file")
        with self.assertRaises(ValueError):
            index.generate(self.root, "demo", publish=True, replace=hashlib.sha256(b"external file").hexdigest())
        self.assertEqual(path.read_bytes(), b"external file")

    @unittest.skipUnless(BROWSER, "使用 --browser 启用本机 Chrome")
    def test_browser(self):
        sys.path.insert(0, str(index.ROOT / "Project/Next/UI09/Code"))
        import qa
        out = Path(tempfile.mkdtemp(prefix="IndexCheck-", dir=self.root.parent))
        for folder in ("Cache", "Chrome"):
            (self.root/folder).mkdir()
        env = qa.tools_env(self.root)
        movie = self.root/"clip.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-n", "-nostdin", "-f", "lavfi", "-i",
                        "color=c=teal:r=24:s=192x128", "-frames:v", "12", "-c:v", "libx264",
                        "-threads", "1", "-pix_fmt", "yuv420p", str(movie)], check=True, env=env,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.fixture(movie.read_bytes())
        preview = index.generate(self.root, "demo")
        final = index.generate(self.root, "demo", publish=True)
        runner = Path(__file__).with_name("check_index.cjs")
        print("隔离截图", out, flush=True)
        subprocess.run([shutil.which("node"), str(runner), str(self.root), str(out), str(preview), str(final)],
                       cwd=self.root, env=env, timeout=65, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


if __name__ == "__main__":
    unittest.main()
