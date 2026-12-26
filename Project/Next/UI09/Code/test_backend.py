"""Isolated UI09 Flask tests. No live service, solver or default state writes."""
import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from flask import Flask

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "Tools/Desktop"))
import UI09
from UI09 import catalog
from UI09.workflow import ORDER

HEAD = {"X-FlowLab-UI": "1"}
API = "/workflow/api/"


def client():
    app = Flask("backend_tests")
    app.testing = True
    UI09.install(app)
    UI09.install(app)
    return app.test_client()


def evidence(key, name, kind="download", **attrs):
    return dict(id=key, title=key, path=name, kind=kind, **attrs)


class TestBackend(unittest.TestCase):
    def setUp(self):
        parent = ROOT / "Results/UI09/Test"
        parent.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(prefix="Backend-", dir=parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "Results/UI09/Test/Local"
        self.files = self.root / "Results/sample"
        self.files.mkdir(parents=True)
        for name in ["a.mp4", "b.mp4", "c.ahp", "Review.html", "private.exe"]:
            (self.files / name).write_bytes(name.encode() * 10)
        self.job = dict(id="hands-1", mode="hands", status="done", title="任务", evidence=[
            evidence("a", "Results/sample/a.mp4", "source"),
            evidence("b", "Results/sample/b.mp4", "ue"),
            evidence("c", "Results/sample/c.ahp", "skeleton"),
            evidence("r", "Results/sample/Review.html", "report")])
        self.found = dict(requirements=[], jobs=[self.job])
        for p in [patch.dict(os.environ, FLOWLAB_WORKFLOW_DIR=str(self.home)),
                  patch.object(UI09, "ROOT", self.root),
                  patch.object(catalog, "collect", return_value=self.found)]:
            p.start()
            self.addCleanup(p.stop)
        self.client = client()
        self.read()

    def read(self):
        r = self.client.get(API + "state")
        self.assertEqual(r.status_code, 200, r.json)
        self.state = r.json
        return self.state

    def post(self, op, code=200, **args):
        body = dict(op=op, revision=self.state["revision"], **args)
        r = self.client.post(API + "update", json=body, headers=HEAD)
        self.assertEqual(r.status_code, code, (op, r.json.get("error")))
        if code == 200:
            self.assertEqual(r.json["revision"], self.state["revision"] + 1)
            self.state = r.json
        else:
            self.assertIn("error", r.json)
        return r.json

    def create(self):
        self.post("createRequirement", title="动作", project="测试", scene="场景", priority="高",
                  actions=[{"title": "转身", "owner": "甲"}, "挥手"])
        self.aid = self.a["id"]
        self.rid = self.state["requirements"][0]["id"]

    @property
    def a(self):
        return self.state["requirements"][0]["actions"][0]

    def edit(self, op, code=200, **kw):
        return self.post(op, code, actionId=self.aid, **kw)

    def ready(self):
        self.create()
        self.edit("linkJob", jobId=self.job["id"])
        self.edit("updateAction", patch=dict(status="已完成", stage="review"))
        self.edit("accept", 400, note="缺工序")
        for key in ORDER:
            self.edit("updateStep", stepId=key, patch={"status": "已完成", "acceptance": "已通过"})
        self.assertNotEqual(self.a["acceptance"], "已通过")

    def test_create_edit_reload_and_blocker(self):
        self.create()
        self.assertEqual(self.state, self.read())
        self.post("addAction", requirementId=self.rid, title="停下")
        self.post("updateRequirement", requirementId=self.rid, patch={"priority": "低"})
        self.edit("updateAction", patch={"blocker": "缺片", "next": "补拍", "stage": "capture"})
        since = self.a["blockedSince"]
        self.assertTrue(since)
        self.edit("updateAction", patch={"owner": "乙", "blocker": "缺主片"})
        self.assertEqual(self.a["blockedSince"], since)
        self.client = client()
        self.assertEqual(self.state, self.read())
        self.assertEqual(len(self.state["requirements"][0]["actions"]), 3)
        self.assertEqual(self.a["status"], "阻塞")
        self.edit("updateAction", patch={"blocker": ""})
        self.assertEqual((self.a["blockedSince"], self.a["status"]), ("", "进行中"))
        self.assertEqual(self.a["history"][0]["snapshot"]["blocker"], "缺主片")
        self.assertNotIn("history", self.a["history"][0]["snapshot"])

    def test_decisions_and_rollback(self):
        self.ready()
        self.edit("addCondition", title="右手")
        self.edit("accept", 400, note="缺条件")
        self.edit("updateCondition", conditionId=self.a["conditions"][0]["id"], acceptance="已通过")
        self.edit("accept", 400, note="")
        self.edit("accept", note="对照通过")
        self.assertEqual(self.a["acceptance"], "已通过")
        accepted = self.a["version"]
        self.edit("revoke", note="复查")
        self.assertEqual(self.a["acceptance"], "待复验")
        self.edit("reject", note="重做")
        self.assertEqual(self.a["acceptance"], "退回")
        self.edit("updateAction", patch={"input": "新角色"}, fromStep="retarget")
        self.assertEqual([s["acceptance"] for s in self.a["steps"]], ["已通过"] * 3 + ["待复验"] * 4)
        self.edit("restore", version=accepted, fromStep="review", note="回看")
        self.assertGreater(self.a["version"], accepted)
        self.assertEqual((self.a["acceptance"], self.a["input"]), ("待复验", ""))
        self.edit("recheck", version=accepted, note="旧版复验")
        self.edit("restore", 404, version=0, note="无此版本")
        self.assertEqual(self.state, self.read())

    def test_step_and_acceptance_rules(self):
        self.create()
        for key, vals in (("ue", {"status": "已跳过", "note": "无"}),
                          ("interaction", {"status": "已跳过"}), ("plan", {"acceptance": "已通过"})):
            self.edit("updateStep", 400, stepId=key, patch=vals)
        self.edit("updateStep", stepId="interaction", patch={"status": "已跳过", "note": "独立动作"})
        self.edit("updateAction", patch={"status": "已完成"})
        for key in ORDER:
            if key != "interaction":
                self.edit("updateStep", stepId=key, patch={"status": "已完成", "acceptance": "已通过"})
        self.edit("accept", 400, note="无视频")
        self.edit("updateStep", stepId="solve", patch={"acceptance": "退回"})
        self.assertEqual(self.a["stage"], "solve")
        self.assertEqual(self.a["steps"][-1]["acceptance"], "待复验")

    def test_job_refresh_and_historical_evidence(self):
        self.ready()
        self.edit("linkJob", 400, jobId=self.job["id"])
        self.edit("accept", note="通过")
        self.job["status"] = "running"
        self.found["jobs"].append(dict(id="new", title="新增", status="done"))
        self.read()
        self.assertEqual(len(self.state["jobs"]), 2)
        self.assertEqual(self.a["acceptance"], "待复验")
        self.assertEqual(self.a["history"][0]["snapshot"]["acceptance"], "已通过")
        self.assertEqual(self.state, self.read())
        self.job["status"] = "done"
        (self.files / "b.mp4").write_bytes(b"new")
        self.read()
        self.assertTrue(self.a["history"][0]["snapshot"]["evidence"][1]["missing"])
        self.assertFalse(self.a["evidence"][1]["missing"])
        self.assertNotEqual(self.a["acceptance"], "已通过")
        self.found["jobs"] = []
        self.read()
        self.assertTrue(self.state["warning"])
        self.edit("unlinkJob", jobId=self.job["id"])
        self.assertEqual(self.a["jobIds"], [])
        self.edit("linkJob", 404, jobId="unknown")

    def test_reference_and_pairing_are_not_proof(self):
        self.job["category"] = "参考基准"
        self.job["issues"] = [{"id": "issue", "title": "问题", "frame": 3}]
        self.ready()
        self.assertEqual(self.a["issues"][0]["frame"], 3)
        self.edit("accept", 400, note="只有参考基准")
        self.job["category"] = "历史作业"
        self.job["evidence"][1]["compare"] = True
        self.edit("accept", 400, note="合成对照")
        self.job["evidence"][1].pop("compare")
        self.job["evidence"][1]["group"] = "unrelated"
        self.read()
        for key in ("ue", "review"):
            self.edit("updateStep", stepId=key, patch={"acceptance": "已通过"})
        self.edit("accept", 400, note="不同组")
        self.edit("unlinkJob", jobId=self.job["id"])
        self.assertFalse(self.a["issues"])

    def test_changed_ue_invalidates_only_downstream(self):
        self.ready()
        self.edit("accept", note="通过")
        (self.files / "b.mp4").write_bytes(b"changed")
        self.edit("updateAction", 409, patch={"owner": "新"})
        self.read()
        self.assertEqual([s["acceptance"] for s in self.a["steps"]], ["已通过"] * 5 + ["待复验"] * 2)
        self.assertEqual(self.a["owner"], "甲")
        self.assertEqual(self.state, self.read())

    def test_catalog_new_conditions_survive_restore(self):
        action = dict(id="a", title="动作", conditions=[])
        self.found["requirements"].append(dict(id="cat", title="清单", actions=[action]))
        self.read()
        self.aid = "a"
        self.edit("addCondition", title="自定")
        action["conditions"].append(dict(id="extra", title="新增"))
        self.read()
        self.assertEqual(len(self.a["conditions"]), 2)
        self.edit("restore", version=1, note="恢复")
        self.assertEqual(self.a["conditions"][0]["id"], "extra")
        self.assertEqual(self.state, self.read())

    def test_catalog_overlay_and_outage(self):
        base = dict(id="cat", title="清单", actions=[dict(id="a", title="目录项", owner="甲")])
        self.found["requirements"].append(base)
        self.read()
        self.post("updateAction", actionId="a", patch={"owner": "乙"})
        self.post("addAction", requirementId="cat", title="新动作")
        base["actions"][0].update(owner="丙", next="新计划")
        base["actions"].append(dict(id="b", title="另一项"))
        self.read()
        self.assertEqual((self.a["owner"], self.a["next"]), ("乙", "新计划"))
        self.assertEqual(len(self.state["requirements"][0]["actions"]), 3)
        with patch.object(catalog, "collect", side_effect=OSError("private")):
            self.assertTrue(self.read()["warning"])
            self.assertNotIn("private", self.state["warning"])
            self.assertEqual(self.a["owner"], "乙")
        self.assertEqual(len(self.read()["requirements"][0]["actions"]), 3)
        with patch.object(catalog, "collect", return_value={"jobs": [self.job, None]}):
            self.assertTrue(self.read()["warning"])
            self.assertEqual(len(self.state["jobs"]), 1)

    def test_corruption_failed_write_and_recovery(self):
        self.create()
        path = self.home / "state.json"
        path.write_bytes(b"{")
        self.assertIn("备用", self.read()["warning"])
        self.assertEqual(self.a["id"], self.aid)
        self.edit("updateAction", patch={"next": "继续"})
        before = path.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.edit("updateAction", 503, patch={"next": "不可写"})
        self.assertEqual(path.read_bytes(), before)
        path.write_bytes(b"{}")
        (self.home / "state.bak.json").write_bytes(b"null")
        self.assertEqual(self.client.get(API + "state").status_code, 503)
        self.edit("updateAction", 503, patch={"next": "不可写"})
        self.assertEqual(path.read_bytes(), b"{}")

    def test_two_writers(self):
        self.create()
        def write(owner):
            payload = dict(revision=self.state["revision"], op="updateAction", actionId=self.aid,
                           patch={"owner": owner})
            return client().post(API + "update", json=payload, headers=HEAD).status_code
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(write, ["甲", "乙"])), [200, 409])
        self.assertEqual(self.read()["revision"], 2)

    def test_access_and_validation(self):
        c = self.client
        for variant in (dict(headers={"Origin": "null"}), dict(headers={"Host": "localhost.evil"}),
                        dict(headers={"Sec-Fetch-Site": "same-site"}), dict(environ_base={"REMOTE_ADDR": "10.0.0.1"})):
            self.assertEqual(c.get(API + "state", **variant).status_code, 403)
        self.assertEqual(c.post(API + "update", json={}).status_code, 403)
        self.assertEqual(c.post(API + "update", headers=HEAD, data="bad").status_code, 415)
        self.assertEqual(c.post(API + "update", headers=HEAD, json={"v": "x"*131072}).status_code, 413)
        self.assertEqual(c.get("/workflow/store.py").status_code, 404)
        self.assertEqual(c.get("/workflow/files/bogus").status_code, 404)
        self.post("createRequirement", 400, title="x", project="p", actions=[dict(title="x", path="any")])
        self.create()
        for payload in ({"acceptance": "已通过"}, {"status": "done"}, {"owner": []}, {"owner": "\ud800"},
                        {"input": {"path": "x"}}, {"version": 5}, {"blockedSince": "yesterday"}):
            self.edit("updateAction", 400, patch=payload)
        self.post("open", 400, path="any")
        self.assertEqual(self.state, self.read())
        with patch.dict(os.environ, FLOWLAB_WORKFLOW_DIR=str(self.root / "outside")):
            self.assertEqual(client().get(API + "state").status_code, 503)
        self.assertFalse((self.root / "outside").exists())

    def test_range_download_missing_and_mutation(self):
        items = self.state["jobs"][0]["evidence"]
        self.assertNotIn('"path"', json.dumps(self.state))
        with self.client.get(items[0]["url"], headers={"Range": "bytes=1-3"}) as res:
            self.assertEqual((res.status_code, res.data), (206, b".mp"))
        self.assertEqual(self.client.get(items[0]["url"], headers={"Range": "bytes=999-"}).status_code, 416)
        with self.client.get(items[2]["url"]) as res:
            self.assertEqual(res.mimetype, "application/octet-stream")
            self.assertIn("attachment", res.headers["Content-Disposition"])
        self.assertIn("本机", self.client.get(items[3]["url"]).get_data(as_text=True))
        (self.files / "a.mp4").write_bytes(b"other")
        self.assertEqual(self.client.get(items[0]["url"]).status_code, 404)
        for name in ("Results/sample/private.exe", "Results/UI09/state.json", "Results/sample/../sample/a.mp4",
                     "Results/sample/a.mp4:x.mp4", "Results/sample/missing.mp4", "Project/readme.md"):
            self.job["evidence"].append(evidence(name.split("/")[-1], name))
        self.read()
        self.assertTrue(self.state["warning"])
        for item in self.state["jobs"][0]["evidence"][4:]:
            self.assertTrue(item["missing"])
            self.assertFalse(item["url"])

    def test_game_scope_and_links(self):
        game = "Project/Next/D-Evaluation/Game01/"
        for part in ("Report", "Runs/R01", "Library", "Runs/R02", "Code"):
            directory = self.root / game / part
            directory.mkdir(parents=True)
            (directory / "clip.mp4").write_bytes(b"file")
            self.job["evidence"].append(evidence(part, game + part + "/clip.mp4"))
        os.link(self.files / "a.mp4", self.files / "other.mp4")
        self.read()
        items = self.state["jobs"][0]["evidence"]
        self.assertTrue(items[0]["missing"])
        self.assertEqual([e["missing"] for e in items[-5:]], [False, False, False, True, True])
        try:
            (self.files / "linked.mp4").symlink_to(self.files / "b.mp4")
        except OSError:
            return  # Windows without developer mode may disallow symlink creation.
        self.job["evidence"].append(evidence("linked", "Results/sample/linked.mp4"))
        self.assertTrue(self.read()["jobs"][0]["evidence"][-1]["missing"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
