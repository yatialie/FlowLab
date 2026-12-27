"""Isolated discovery tests. Run with the local runtime and -B."""
import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Desktop/UI09"))
import catalog


def action(key):
    return dict(id=key, title="动作", status="待规划")


def requirement(key, *actions):
    return dict(id=key, title="需求", scene=key[-2:] + " · 位置", actions=list(actions))


def mp4_tables(name, frames, rate=30):
    """Minimal in-memory MP4 tables, not a playable test recording."""
    def box(tag, payload):
        return struct.pack(">I4s", len(payload) + 8, tag) + payload
    sizes = box(b"stsz", struct.pack(">III", 0, 0, frames))
    times = box(b"stts", struct.pack(">IIII", 0, 1, frames, 1))
    description = box(b"stsd", bytes(40) + struct.pack(">HH", 1920, 1440))
    info = box(b"minf", box(b"stbl", sizes + times + description))
    mdhd = box(b"mdhd", bytes(12) + struct.pack(">I", rate))
    hdlr = box(b"hdlr", bytes(8) + b"vide")
    track = box(b"trak", box(b"mdia", mdhd + hdlr + info))
    return box(b"ftyp", b"isom") + box(b"moov", track) + box(b"mdat", name.encode())


class Discovery(unittest.TestCase):
    def setUp(self):
        base = ROOT / "Results/UI09/Test"
        base.mkdir(parents=True, exist_ok=True)
        self.assertEqual(base.resolve(), base)
        self.root = Path(self.enter_workspace(base))
        change = patch.dict(os.environ, FLOWLAB_WORKFLOW_DIR=str(self.root))
        change.start()
        self.addCleanup(change.stop)

    def enter_workspace(self, base):
        workspace = tempfile.TemporaryDirectory(dir=base, prefix="Catalog-")
        self.addCleanup(workspace.cleanup)
        return workspace.name

    def write(self, name, content=b"demo"):
        dest = self.root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(content, bytes):
            content = json.dumps(content, ensure_ascii=False).encode("utf8")
        dest.write_bytes(content)
        return dest

    def snapshot(self):
        result = catalog.collect(self.root)
        json.dumps(result, allow_nan=False)
        return result

    def test_empty_and_broken_manifest(self):
        self.assertEqual(self.snapshot(), dict(requirements=[], jobs=[]))
        self.write("Results/UI09/Imports/morning.json", b"{")
        self.write("Results/UI09/Imports/object01.json", {"requirements": [None, {}]})
        self.write("Results/UI01/" + "0"*32 + "/task.json", b"[]" * 300000)
        self.write("FlowHMR/output/web_jobs/20000101_000000_000000/job.json", {"id": "wrong"})
        self.assertEqual(self.snapshot()["requirements"], [])
        self.assertEqual(self.snapshot()["jobs"], [])

    def test_import_merges_without_authorizing_evidence_or_decisions(self):
        first = action("object01-cup-take")
        first.update(acceptance="退回", conditions=[dict(id="trial", title="条件", acceptance="已通过")])
        cup = requirement("object01-cup", first)
        cup["scene"] = "08 · 位置"
        review = self.write("Results/Object01/QA/Review.md")
        self.write("Results/UI09/Imports/object01.json",
                   dict(requirements=[cup], reviewSha256=hashlib.sha256(review.read_bytes()).hexdigest()))
        second = action("morning-08-01")
        second.update(acceptance="已通过", history=[{}], jobIds=["other"],
                      evidence=[dict(path="Results/elsewhere.mp4", kind="ue", url="http://invalid")])
        source = dict(cup, priority="中", actions=[second, first, second])
        self.write("Results/UI09/Imports/morning.json", dict(requirements=[source]))
        self.write("Results/elsewhere.mp4")
        self.write("Results/WorkflowReferences/Morning59/Scene08.mp4")
        result, = self.snapshot()["requirements"]
        self.assertEqual(result["priority"], "中")
        one, two = result["actions"]
        self.assertEqual(one["acceptance"], "退回")
        self.assertEqual(one["conditions"][0]["acceptance"], "已通过")
        self.assertEqual(one["evidence"][0]["group"], "S1-A")
        self.assertEqual(one["evidence"][-1]["group"], "morning-08")
        self.assertEqual(two["acceptance"], "未决")
        self.assertFalse(two["jobIds"] or two["history"])
        ref, = two["evidence"]
        self.assertEqual((ref["kind"], ref["fps"], ref["group"]), ("report", 60, "morning-08"))
        self.assertNotIn("url", ref)
        review.write_bytes(b"changed")
        updated = self.snapshot()["requirements"][0]["actions"][0]
        self.assertEqual(updated["conditions"][0]["acceptance"], "待复验")

    def test_references_require_matching_scene_and_action(self):
        reqs = [requirement("morning-01", action("morning-01-01"), action("morning-02-01")),
                requirement("morning-45", action("morning-45-01")),
                dict(requirement("morning-03", action("morning-03-01")), scene="02 · 位置")]
        self.write("Results/UI09/Imports/morning.json", dict(requirements=reqs))
        for number in ("01", "02", "03", "45"):
            self.write(f"Results/WorkflowReferences/Morning59/Scene{number}.mp4")
        self.assertEqual([len(a["evidence"]) for r in self.snapshot()["requirements"]
                          for a in r["actions"]], [1, 0, 0, 0])

    def test_object_streams_and_clock(self):
        self.write("Results/UI09/Imports/object01.json", dict(requirements=[
            requirement("object01-torch", action("object01-torch-focus"))]))
        base = "Results/Object01/Capture/S1-Torch"
        export = base + "/UserRuns/Near-20000101-000000-00000000/Export"
        self.write(base + "/check.json", dict(folder=export, fps=60))
        self.write(base + "/input.mp4")
        self.write(export + "/Performance.ahp")
        self.write("Results/Object01/UE/Raw01/S1-Torch/UE.mp4")
        self.write("Deliveries/FlowLab-Object01/Clips/S1-Torch.mp4")
        items = self.snapshot()["requirements"][0]["actions"][0]["evidence"]
        self.assertEqual([x["kind"] for x in items], ["source", "skeleton", "ue", "report"])
        self.assertTrue(all(x["fps"] == 60 and x["group"] == "S1-Torch" for x in items))
        self.assertTrue(items[3]["compare"])
        self.assertEqual(items[1]["format"], "ahp")

    def prepare_s3(self, play="Play"):
        first = dict(action("object01-cup-take"), status="进行中", acceptance="待复验",
                     issues=[dict(id="old", title="旧版问题", group="S2-B", frame=1)])
        cup = dict(requirement("object01-cup", first), scene="08 · 位置")
        torch = requirement("object01-torch", action("object01-torch-focus"))
        old = self.write("Results/Object01/QA/Review.md")
        self.write("Results/UI09/Imports/object01.json",
                   dict(requirements=[cup, torch], reviewSha256=hashlib.sha256(old.read_bytes()).hexdigest()))
        self.write("Results/WorkflowReferences/Morning59/Scene08.mp4")
        self.write("Results/Object01/UE/S2-BC/UE.mp4")
        manifest = dict(schema="Object01.S3.1", enabled=True, fps=30, frames=170, playFrames=285, sha256={},
                        issues=[dict(case="Offset", frame=2, title="检查末帧"),
                                dict(case="Other", frame=2, title="其他组"),
                                dict(case=play, frame=260, title="检查按键"),
                                dict(case="Small", frame=170, title="越界")])
        for key, name in {**catalog.S3_FILES, **catalog.S3_EXTRAS}.items():
            is_interactive = key.partition(".")[2] in catalog.S3_PLAY
            n = manifest["playFrames"] if is_interactive else manifest["frames"]
            data = key.encode()
            if name.endswith(".mp4"):
                data = mp4_tables(key, n)
            elif name.endswith(".ahp"):
                data = struct.pack("<4sIIIf", b"AHP1", 1, n, 66, 30)
                data += bytes(67*32 + n*463*4 - len(data))
            elif name.endswith(".bin"):
                data = b"".join(struct.pack("<I", i) + bytes(66*28) for i in range(n))
            elif name.endswith(".csv"):
                data = b"" if key.startswith("frames.") else b"frame,info\n"
                data += "".join(f"{i},{i%100 if is_interactive else i}\n" for i in range(n)).encode()
                if key == "events":
                    data = b"frame,time_s,event\n6,0.2,grip\n120,4,release\n"
            self.write(name, data)
            if is_interactive and not key.endswith("." + play):
                continue
            manifest["sha256"][key] = hashlib.sha256(data).hexdigest()
        return manifest

    def test_s3_is_opt_in_whole_and_separate(self):
        manifest = self.prepare_s3()
        old = self.snapshot()
        self.write(catalog.S3_MANIFEST, dict(manifest, enabled=False))
        self.assertEqual(self.snapshot(), old)
        self.write(catalog.S3_MANIFEST, manifest)
        after = self.snapshot()
        self.assertNotIn("warnings", after)
        self.assertEqual(after["requirements"][1], old["requirements"][1])
        before = old["requirements"][0]["actions"][0]
        cup = after["requirements"][0]["actions"][0]
        self.assertEqual(cup["evidence"][-len(before["evidence"]):], before["evidence"])
        self.assertEqual(cup["issues"][2:], before["issues"])
        self.assertEqual(cup["issues"][0]["group"], "S3-Offset")
        self.assertEqual(cup["issues"][0]["seconds"], 2/30)
        self.assertEqual(cup["issues"][1]["group"], "S3-Play")
        self.assertEqual(cup["issues"][1]["seconds"], 260/30)
        self.assertEqual({**cup, "issues": [], "evidence": []}, {**before, "issues": [], "evidence": []})
        self.assertEqual(cup["evidence"][0]["group"], "S3-Normal")
        for case in ("Normal", "Small", "Offset", "Both"):
            tracks = [e for e in cup["evidence"] if e["group"] == "S3-" + case]
            self.assertEqual([e["kind"] for e in tracks[:4]], ["source", "source", "skeleton", "ue"])
            self.assertEqual(tracks[2]["format"], "ahp")
            self.assertTrue(tracks[2]["path"].endswith("/" + case + ".ahp"))
            self.assertTrue(all(e["reference"] and "受控" in e["groupTitle"] for e in tracks))
            self.assertTrue(all(e["frames"] == 170 and e["fps"] == 30 for e in tracks[:4]))
            self.assertTrue(any(e.get("compare") for e in tracks))
        play = [e for e in cup["evidence"] if e["group"] == "S3-Play"]
        self.assertEqual(play[0]["frames"], 285)
        self.assertEqual([e["kind"] for e in play if e["kind"] != "report"], ["ue"])
        self.assertFalse(any(e["path"].endswith((".cmd", ".bin")) for e in cup["evidence"]))

    def test_s3_four_variants_without_play_and_no_cross_clock(self):
        valid = self.prepare_s3()
        hashes = valid["sha256"]
        valid.pop("playFrames")
        self.write(catalog.S3_MANIFEST, valid)
        self.assertIn("warnings", self.snapshot())
        valid["sha256"] = {k: v for k, v in hashes.items() if k in catalog.S3_FILES}
        self.write(catalog.S3_MANIFEST, valid)
        result = self.snapshot()
        self.assertNotIn("warnings", result)
        cup = result["requirements"][0]["actions"][0]
        self.assertNotIn("S3-Play", {e["group"] for e in cup["evidence"] + cup["issues"]})

    def test_s3_play2_is_explicit_whole_and_has_no_fallback(self):
        selected = self.prepare_s3(play="Play2")
        old = self.snapshot()["requirements"]
        self.write(catalog.S3_MANIFEST, selected)
        state = self.snapshot()
        self.assertNotIn("warnings", state)
        cup = state["requirements"][0]["actions"][0]
        play = [e for e in cup["evidence"] if e["group"].startswith("S3-Play")]
        self.assertEqual(len(play), 5)
        self.assertTrue(all(e["group"] == "S3-Play2" and "/S3-Play2/" in e["path"] for e in play))
        self.assertEqual(cup["issues"][1]["group"], "S3-Play2")
        hashes = selected["sha256"]
        for key in ("ue.Play", "control.Play", "runtime.Play", "poses.Play", "ue.Play3", "ue.Play2/../Play"):
            old_file = self.root / catalog.S3_EXTRAS.get(key, catalog.S3_EXTRAS["ue.Play"])
            extra = {key: hashlib.sha256(old_file.read_bytes()).hexdigest()}
            self.write(catalog.S3_MANIFEST, dict(selected, sha256={**hashes, **extra}))
            self.assertEqual(self.snapshot()["requirements"], old, key)
        self.write(catalog.S3_MANIFEST, selected)
        self.write(catalog.S3_EXTRAS["ue.Play2"], b"")
        self.assertTrue((self.root / catalog.S3_EXTRAS["ue.Play"]).stat().st_size)
        self.assertEqual(self.snapshot()["requirements"], old)

    def test_s3_play3_uses_only_selected_interactive_run(self):
        selected = self.prepare_s3(play="Play3")
        old = self.snapshot()["requirements"]
        self.write(catalog.S3_MANIFEST, selected)
        state = self.snapshot()
        self.assertNotIn("warnings", state)
        cup = state["requirements"][0]["actions"][0]
        play = [e for e in cup["evidence"] if e["group"].startswith("S3-Play")]
        self.assertEqual(len(play), 6)
        self.assertTrue(any(e["path"].endswith("/dock.csv") for e in play))
        self.assertTrue(all(e["group"] == "S3-Play3" and "/S3-Play3/" in e["path"] for e in play))
        self.assertEqual(cup["issues"][1]["group"], "S3-Play3")
        hashes = selected["sha256"]
        for key in ("ue.Play", "ue.Play2", "control.Play2", "poses.Play", "ue.Play4", "ue.Other"):
            bad = {**hashes, key: hashes["ue.Play3"]}
            self.write(catalog.S3_MANIFEST, dict(selected, sha256=bad))
            self.assertEqual(self.snapshot()["requirements"], old, key)
        self.write(catalog.S3_MANIFEST, selected)
        self.write(catalog.S3_EXTRAS["ue.Play3"], b"")
        self.assertEqual(self.snapshot()["requirements"], old)

    def test_s3_rejects_unlisted_paths_and_incomplete_batches(self):
        valid = self.prepare_s3()
        old = self.snapshot()["requirements"]
        hashes = valid["sha256"]
        for bad in (dict(valid, path="../other.mp4"), dict(valid, enabled=1),
                    dict(valid, sha256={**hashes, "../../x": "f"*64}),
                    dict(valid, sha256={k:v for k,v in hashes.items() if k != "ue.Both"}),
                    dict(valid, sha256={**hashes, "ue.Small": hashes["source.A"]}),
                    dict(valid, sha256={**hashes, "source.B": "0"*64}),
                    dict(valid, frames=4), dict(valid, fps=60), b"{"):
            self.write(catalog.S3_MANIFEST, bad)
            state = self.snapshot()
            self.assertTrue(state["warnings"])
            self.assertEqual(state["requirements"], old)
        self.write(catalog.S3_MANIFEST, valid)
        self.assertNotIn("warnings", self.snapshot())
        source = self.root / catalog.S3_FILES["ue.Normal"]
        original = source.read_bytes()
        source.write_bytes(original[:-1] + b"x")
        self.assertEqual(self.snapshot()["requirements"], old)
        source.write_bytes(original)
        self.assertNotIn("warnings", self.snapshot())
        os.link(source, self.root / "other.mp4")
        self.assertEqual(self.snapshot()["requirements"], old)

    def test_s3_rejects_signed_but_misaligned_assets(self):
        valid = self.prepare_s3()
        old = self.snapshot()["requirements"]
        for key, data in (("source.B", mp4_tables("wrong", 170, 60)),
                          ("ue.Small", mp4_tables("short", 169)),
                          ("ue.Offset", mp4_tables("cut", 170)[:-1]),
                          ("grip.Both", b"AHP1"),
                          ("events", b"frame,time_s,event\n170,5.6,release\n"),
                          ("motion", b"frame,x\n0,a\n1,b\n1,c\n")):
            path = self.root / catalog.S3_FILES[key]
            original = path.read_bytes()
            path.write_bytes(data)
            hashes = {**valid["sha256"], key: hashlib.sha256(data).hexdigest()}
            self.write(catalog.S3_MANIFEST, dict(valid, sha256=hashes))
            self.assertEqual(self.snapshot()["requirements"], old, key)
            path.write_bytes(original)
        for key in ("control.Both", "poses.Normal", "frames.Play"):
            path = self.root / catalog.S3_EXTRAS[key]
            original = path.read_bytes()
            data = original[1:] if key != "control.Both" else original.replace(b"1,1\n", b"1,2\n", 1)
            path.write_bytes(data)
            hashes = {**valid["sha256"], key: hashlib.sha256(data).hexdigest()}
            self.write(catalog.S3_MANIFEST, dict(valid, sha256=hashes))
            self.assertEqual(self.snapshot()["requirements"], old, key)
            path.write_bytes(original)

    def prepare_s4(self):
        previous = self.prepare_s3("Play3")
        self.write(catalog.S3_MANIFEST, previous)
        batch = dict(schema="Object01.S4.1", enabled=True, fps=30, frames=170, playFrames=210,
                     issues=[dict(case="Play", frame=180, title="检查交互")], sha256={})
        hashes = batch["sha256"]

        def sign(key, data):
            path = self.write(catalog.S4_FILES[key], data)
            hashes[key] = hashlib.sha256(path.read_bytes()).hexdigest()

        for key in ("series", "source.A", "source.B"):
            hashes[key] = previous["sha256"][key]
        sign("events", b"frame,time_s,event\n30,1,grip\n145,4.833333,release\n")
        sign("motion", ("frame,phase\n" + "".join(f"{i},{2 if 36<=i<134 else 0}\n" for i in range(170))).encode())
        sign("ownership", ("frame,attached,finger_locked\n" + "".join(
            f"{i},{int(36<=i<134)},{int(30<=i<145)}\n" for i in range(170))).encode())
        sign("review", b"isolated review")
        sign("qa", b"isolated audit")
        sign("captureIndex", dict(artifacts={"series.csv": hashes["series"]},
                                  view_a={"input.mp4": hashes["source.A"]},
                                  view_b={"input.mp4": hashes["source.B"]}))
        for case in catalog.CUP_CASES:
            key = "grip." + case
            data = (self.root / catalog.S3_FILES[key]).read_bytes()
            sign(key, data[:-1] + b"4")
        sign("gripIndex", dict(status="generated", version="S4", frames=170, fps=30,
                               variants={k: {"sha256": hashes["grip." + k]} for k in catalog.CUP_CASES},
                               ownership=dict(attach=36, detach=134), marks=dict(grip=30, release=145),
                               source=dict(pairHash=hashes["series"]),
                               motionHash=hashes["motion"], eventHash=hashes["events"]))
        receipts = [dict(Path=catalog.S4_FILES[k], Hash=v.upper()) for k, v in hashes.items()
                    if k in ("motion", "events", "ownership") or k.startswith("grip.")]
        for take, case in enumerate((*catalog.CUP_CASES, "Play")):
            play = case == "Play"
            frames = batch["playFrames"] if play else batch["frames"]
            sign("inputs." + case, receipts)
            sign("ue." + case, mp4_tables("S4" + case, frames))
            rows = ["frame,source_frame,mode,take,active"]
            for i in range(frames):
                rows.append(f"{i},{i%170},{'READY' if play else 'REPLAY'},{take},{int(36<=i<134)}")
            sign("control." + case, ("\n".join(rows) + "\n").encode())
        return batch

    def test_s4_pinned_batch_precedes_s3_and_keeps_old_failures(self):
        batch = self.prepare_s4()
        self.write(catalog.S4_MANIFEST, batch)
        state = self.snapshot()
        self.assertNotIn("warnings", state)
        cup = state["requirements"][0]["actions"][0]
        self.assertEqual(cup["acceptance"], "待复验")
        self.assertEqual(cup["evidence"][0]["group"], "S4-Normal")
        self.assertEqual(cup["issues"][0]["group"], "S4-Play")
        self.assertEqual(cup["issues"][1]["group"], "S2-B")
        groups = {e["group"] for e in cup["evidence"]}
        self.assertIn("S2-BC", groups)
        self.assertFalse(any(g.startswith("S3-") for g in groups))
        self.assertEqual({g for g in groups if g.startswith("S4-")},
                         {"S4-Normal", "S4-Small", "S4-Offset", "S4-Both", "S4-Play"})
        items = [e for e in cup["evidence"] if e["group"].startswith("S4-")]
        self.assertTrue(all(e["reference"] and "受控" in e["groupTitle"] for e in items))
        self.assertFalse(any(e["path"].endswith(".json") for e in items))
        self.assertTrue(any(e["path"].endswith("ownership.csv") for e in items))
        self.write(catalog.S4_MANIFEST, dict(batch, schema="Object01.S3.1"))
        rejected = self.snapshot()
        self.assertTrue(rejected["warnings"])
        self.assertFalse(any(e["group"].startswith(("S3-", "S4-"))
                             for e in rejected["requirements"][0]["actions"][0]["evidence"]))

    def test_s4_rejects_mixed_inputs_and_distinguishes_hand_and_fingers(self):
        batch = self.prepare_s4()
        for key, start, wrong in (
                ("control.Small", b"0,0,REPLAY,1,", b"0,0,REPLAY,2,"),
                ("control.Play", b"0,0,READY", b"0,0,REPLAY"),
                ("inputs.Both", b"/Grip/S4/", b"/Grip/S3/"),
                ("inputs.Play", b"Normal.ahp", b"Small.ahp"),
                ("gripIndex", b'"S4"', b'"S3"'),
                ("ownership", b"\n30,0,1", b"\n30,1,1"),
                ("motion", b"\n134,0", b"\n134,2")):
            path = self.root / catalog.S4_FILES[key]
            original = path.read_bytes()
            self.assertIn(start, original)
            bad = original.replace(start, wrong, 1)
            path.write_bytes(bad)
            hashes = {**batch["sha256"], key: hashlib.sha256(bad).hexdigest()}
            self.write(catalog.S4_MANIFEST, dict(batch, sha256=hashes))
            self.assertTrue(self.snapshot().get("warnings"), key)
            path.write_bytes(original)
        for extra in ("ue.Play3", "verified.Play2", "ue.Normal/../Play", "path"):
            self.write(catalog.S4_MANIFEST, dict(batch, sha256={**batch["sha256"], extra: "0"*64}))
            self.assertTrue(self.snapshot().get("warnings"), extra)

    def test_desktop_progress_completion_and_removal(self):
        key = "a"*32
        folder = "Results/UI01/" + key
        info = dict(id=key, preset="lidar", ext=".zip", paired=True, name="片段",
                    progress=1, status="running", message="私有信息")
        self.write(folder + "/task.json", info)
        self.write(folder + "/run.log", b"x"*65536 + b"\n@@ 0.725 test\n@@ 0.850 test\n")
        self.write(folder + "/Run/constant.mp4")
        self.write(folder + "/Run/Export/summary.json", dict(fps=30))
        self.write(folder + "/Run/Export/Performance.ahp")
        running, = self.snapshot()["jobs"]
        self.assertEqual((running["status"], running["progress"]), ("running", 85))
        self.assertNotIn("私有信息", json.dumps(running, ensure_ascii=False))
        self.assertEqual([e["kind"] for e in running["evidence"]], ["source"])
        self.write(folder + "/Run/Export/Fingertips.csv")
        self.write(folder + "/Run/Export/Performance-UE.mp4")
        self.write(folder + "/Run/Export/Performance-Compare.mp4")
        self.write(folder + "/Run/Export/review.csv", b"frame,reason\n12,interpolated\n12,unknown\n")
        self.write(folder + "/task.json", dict(info, status="done", progress=100))
        done, = self.snapshot()["jobs"]
        self.assertEqual(done["id"], running["id"])
        self.assertEqual((done["mode"], done["status"]), ("lidar", "done"))
        self.assertIn("UI07", done["module"])
        self.assertEqual(done["statusLabel"], "已完成")
        issue, = done["issues"]
        self.assertEqual((issue["frame"], issue["seconds"], issue["group"]), (12, 0.4, done["id"]))
        self.assertEqual([e["kind"] for e in done["evidence"]][:3], ["source", "skeleton", "ue"])
        self.write(folder + "/task.json", dict(info, status="failed"))
        self.assertEqual(self.snapshot()["jobs"][0]["status"], "failed")
        self.write(folder + "/task.json", dict(info, id="mismatch"))
        self.assertFalse(self.snapshot()["jobs"])

    def test_body_ue_and_mmr_are_separate(self):
        key = "0"*32
        for origin in ("UI02", "UI03"):
            base = f"Results/{origin}/{key}"
            self.write(base + "/task.json", dict(id=key, status="done", mode="body", ext=".mp4"))
            self.write(base + "/input.mp4")
            self.write(base + "/Manny/Compare.mp4")
            self.write(base + "/Manny/A_Body_" + key[:12] + ".fbx")
        self.write(base + "/Manny/Blender/Manny.blend")
        self.write("Results/UI05/R03/FlowLab-Compare.mp4")
        web = "20000101_000000_123456"
        folder = "FlowHMR/output/web_jobs/" + web
        self.write(folder + "/job.json", dict(id=web, status="done", fps=30))
        self.write(folder + "/motion.fbx")
        result = self.snapshot()
        self.assertFalse(result["requirements"])
        self.assertEqual({j["module"] for j in result["jobs"]}, {"UI01", "UI02", "UI03", "UI05"})
        self.assertEqual(len({j["id"] for j in result["jobs"]}), 4)
        evidence = [e for job in result["jobs"] for e in job["evidence"]]
        self.assertFalse(any(e["kind"] == "ue" for e in evidence))
        self.assertEqual(sum(bool(e.get("compare")) for e in evidence), 3)
        self.assertEqual(sum(e["path"].endswith(".blend") for e in evidence), 1)

    def test_game_is_reference_with_delayed_replay(self):
        game = catalog.GAME
        case = dict(id="B01", title="参考", fps=30)
        self.write(game + "/Library/library.json", dict(cases=[case, case, dict(case, id="../B02")]))
        self.write(game + "/Report/verified.json", dict(cases=[dict(id="B01", first=3)]))
        self.write(game + "/Report/events.csv", b"id,start,alert,first_detail\nB01,1,missing,first")
        self.write(game + "/Report/Clips/B01.mp4")
        self.write(game + "/Library/B01/rgb.mp4")
        self.write(game + "/Runs/R01/Play/B01/rgb.mp4")
        state = self.snapshot()
        self.assertFalse(state["requirements"])
        job, = state["jobs"]
        self.assertEqual(job["category"], "参考基准")
        self.assertFalse(any(e["kind"] == "ue" for e in job["evidence"]))
        self.assertEqual(job["issues"][0]["frame"], 1)

    def test_body_preview_requires_verified_matching_clocks(self):
        game = catalog.GAME
        case = dict(id="B02", title="参考", fps=30, frames=2)
        self.write(game + "/Library/library.json", dict(cases=[case]))
        self.write(game + "/Report/verified.json", dict(cases=[dict(id="B02", first=0, source=2, output=2)]))
        self.write(game + "/Runs/R01/B02/Manny/take.json", dict(mode="body", fps=30, frames=2))
        self.write(game + "/Runs/R01/Play/B02/poses.csv")
        for section in ("Library", "Runs/R01/Play"):
            self.write(f"{game}/{section}/B02/proof.json", dict(n=2))
            self.write(f"{game}/{section}/B02/rgb.mp4")
        def preview():
            return [e for e in self.snapshot()["jobs"][0]["evidence"] if e.get("format") == "ue-poses-csv"]
        csv, = preview()
        self.assertEqual((csv["frames"], csv["startFrame"], csv["role"]), (2, 0, "skeleton"))
        self.assertTrue(csv["reference"])
        self.write(game + "/Runs/R01/Play/B02/proof.json", dict(n=1))
        self.assertEqual(preview(), [])

    def test_ignore_unknown_files_paths_hardlinks_and_legacy_sources(self):
        key = "f"*32
        base = "Results/UI01/" + key
        record = dict(id=key, name="X:\\private\\name.mp4", status="done", ext="/../private.mp4")
        self.write(base + "/task.json", record)
        self.write(base + "/private.mp4")
        self.write(base + "/Run/Export/secret.mp4")
        self.write(base + "/Run/Export/Performance.cmd")
        legacy = catalog.LEGACY + "/20000101-000000-aaaaaaaa"
        self.write(legacy + "/input.json", dict(source=base + "/private.mp4", fps=30))
        self.write(legacy + "/Export/说明.md")
        os.link(self.root / base / "private.mp4", self.root / base / "Run/Export/Performance.ahp")
        state = self.snapshot()
        self.assertEqual(len(state["jobs"]), 2)
        self.assertNotIn("private", json.dumps(state))
        self.assertFalse(any(j["evidence"] for j in state["jobs"]))

    def test_skip_reparse_directories(self):
        key = "a"*32
        folder = self.write(f"Results/UI01/{key}/task.json", dict(id=key, status="running")).parent
        original = Path.lstat
        def junction(path):
            info = original(path)
            if path == folder:
                return type("Reparse", (), dict(st_mode=info.st_mode, st_file_attributes=0x400))
            return info
        self.assertEqual(len(self.snapshot()["jobs"]), 1)
        with patch.object(Path, "lstat", junction):
            self.assertEqual(self.snapshot()["jobs"], [])

    def test_anonymous_report_does_not_create_a_requirement(self):
        key = "ab"*16
        base = f"Results/Interaction01/Published/{key}"
        text = "参考作业，尚未验证。".encode()
        self.write(base + "/review.md", text)
        doc = dict(schema="Interaction01.1", id=key, status="failed", mode="hands",
                   files={"review.md": dict(sha256=hashlib.sha256(text).hexdigest(), bytes=len(text))})
        self.write(base + "/manifest.json", doc)
        self.write(base + "/unknown.mp4")
        self.write("Results/Interaction01/Published/not-a-job/manifest.json", doc)
        first = self.snapshot()
        self.assertFalse(first["requirements"])
        job, = first["jobs"]
        self.assertEqual((job["id"], job["statusLabel"]), ("interaction01-" + key, "失败"))
        item, = job["evidence"]
        self.assertTrue(item["reference"])
        self.assertEqual(item["path"], base + "/review.md")
        self.write(base + "/review.md", b"x"*len(text))
        invalid = self.snapshot()
        self.assertEqual(invalid["jobs"], [])
        self.assertTrue(invalid.get("warnings"))

    def test_published_manifest_rejects_extra_paths_in_isolation(self):
        self.write("Results/UI09/Imports/morning.json", dict(requirements=[
            requirement("morning-01", action("morning-01-01"))]))
        for i, extra in enumerate(({"url": "file:///test"}, {"path": "elsewhere"},
                                   {"files": {"../input.mp4": {}}}, {"id": "wrong"},
                                   {"mode": []}, {"status": ["failed"]}, {"files": []})):
            key = f"{i:032x}"
            doc = dict(schema="Interaction01.1", id=key, status="failed", files={"review.md": {}})
            self.write(f"Results/Interaction01/Published/{key}/manifest.json", {**doc, **extra})
        state = self.snapshot()
        self.assertEqual(len(state["requirements"]), 1)
        self.assertEqual(state["jobs"], [])
        self.assertTrue(state["warnings"])
        self.assertNotIn("elsewhere", str(state))


if __name__ == "__main__":
    unittest.main()
