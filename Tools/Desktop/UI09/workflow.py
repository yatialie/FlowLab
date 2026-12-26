"""Compose read-only production evidence and versioned user decisions."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

STEPS = dict(plan="需求与拍摄要求", capture="模拟或实采", solve="识别", retarget="角色适配",
             interaction="交互", ue="UE 实机", review="验收交付")
ORDER = tuple(STEPS)
STATUS = ("待规划", "进行中", "已完成", "失败", "阻塞")
ACCEPTANCE = ("未决", "待复验", "退回", "已通过")
REQ = {"project", "scene", "title", "priority"}
ACTION = {"title", "owner", "next", "input"}
FIELDS = ACTION | {"stage", "status", "blocker"}
EDITABLE = FIELDS | {"blockedSince", "acceptance", "decision", "conditions", "steps",
                     "updatedAt", "jobIds", "version"}
OPS = {
    "createRequirement": REQ | {"actions"}, "updateRequirement": {"requirementId", "patch"},
    "addAction": ACTION | {"requirementId"}, "updateAction": {"actionId", "patch", "fromStep"},
    "updateStep": {"actionId", "stepId", "patch"}, "addCondition": {"actionId", "title"},
    "updateCondition": {"actionId", "conditionId", "acceptance", "note"},
    "linkJob": {"actionId", "jobId"}, "unlinkJob": {"actionId", "jobId"},
    "accept": {"actionId", "note"}, "reject": {"actionId", "note"}, "revoke": {"actionId", "note"},
    "recheck": {"actionId", "note", "version", "fromStep"},
    "restore": {"actionId", "note", "version", "fromStep"},
}


class Invalid(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def uid():
    return uuid4().hex


def pick(obj, names):
    return {k: obj[k] for k in names if k in obj}


def fields(obj, names):
    if not isinstance(obj, dict) or not obj or obj.keys() - names:
        raise Invalid("请检查提交的字段。")
    return {k: text(v, k in ("title", "project")) for k, v in obj.items()}


def text(value, required=False):
    if (not isinstance(value, str) or len(value) > 2048 or required and not value.strip()
            or any(ord(c) < 32 and c not in "\t\n\r" or 0xd800 <= ord(c) <= 0xdfff for c in value)):
        raise Invalid("请填写有效内容，每项最多 2048 字。")
    return value.strip()


def choice(value, options):
    if value not in options:
        raise Invalid("请选择有效的工序、状态或优先级。")
    return value


def find(items, key):
    for item in items:
        if item["id"] == key:
            return item
    raise Invalid("未找到相应记录，请刷新。", 404)


def action(row, source):
    a = dict(id=row["id"], title=row["title"], owner="", next="", input="", stage="plan",
             status="待规划", acceptance="未决", decision="", blocker="", blockedSince="",
             updatedAt="", evidence=[], conditions=[], issues=[], jobIds=[], jobStates={}, source=source, version=1)
    a.update(pick(row, FIELDS | {"blockedSince", "updatedAt", "evidence", "conditions", "issues",
                                 "jobIds", "module", "mode", "note", "summary"}))
    if row.get("acceptance") in ("退回", "待复验"):
        a["acceptance"] = row["acceptance"]
    supplied = {s["id"]: s for s in row.get("steps", [])}
    a["steps"] = [dict({"id": key, "title": title, "status": "待规划", "acceptance": "未决", "note": ""},
                       **supplied.get(key, {})) for key, title in STEPS.items()]
    a["conditions"] = [dict({"acceptance": "未决", "note": ""}, **s) for s in a["conditions"]]
    return a


def new_action(row):
    vals = fields({"title": row} if isinstance(row, str) else row, ACTION)
    return action(dict(vals, id=uid(), title=text(vals.get("title"), True), updatedAt=now()), "user")


def invalidate(a, start, skip_current=False):
    first = ORDER.index(choice(start, ORDER)) + int(skip_current)
    for step in a["steps"][first:]:
        if step["status"] != "已跳过" and (step["status"] == "已完成" or step["acceptance"] == "已通过"):
            step["acceptance"] = "待复验"
    if first <= ORDER.index("ue"):
        for condition in a["conditions"]:
            if condition["acceptance"] == "已通过":
                condition["acceptance"] = "待复验"
    a.update(acceptance="待复验", decision="")


def changed_step(before, after):
    if before["input"] != after["input"]:
        return "capture"
    affected = []
    if before["jobStates"] != after["jobStates"]:
        affected.append("solve")
    if before["conditions"] != after["conditions"]:
        affected.append("review")
    stages = {"source": "capture", "skeleton": "solve", "ue": "ue"}

    def signatures(a):
        return {(e["kind"], e.get("jobId"), e.get("group"), e.get("path"), e.get("fps"),
                 e.get("_stamp")) for e in a["evidence"]}

    for kind, *_ in signatures(before) ^ signatures(after):
        affected.append(stages.get(kind, "review"))
    return min(affected, key=ORDER.index, default=None)


def required_conditions(a, base):
    # Restoring an old version must not bypass newly introduced requirements.
    saved = {row["id"]: row for row in a["conditions"]}
    for current in base["conditions"]:
        item = saved.get(current["id"])
        if not item:
            a["conditions"].append(deepcopy(current))
        elif item["title"] != current["title"]:
            item.update(title=current["title"], acceptance="待复验")


def edit_action(a, patch, start):
    vals = fields(patch, FIELDS)
    prev = a.copy()
    a.update(vals)
    choice(a["stage"], ORDER)
    choice(a["status"], STATUS)
    if a["blocker"]:
        if not prev["blocker"]:
            a["blockedSince"] = now()
        a["status"] = "阻塞"
    else:
        a["blockedSince"] = ""
        if prev["blocker"] and a["status"] == "阻塞":
            a["status"] = "进行中"
        if a["status"] == "阻塞":
            raise Invalid("请填写卡点。")
    if a["input"] != prev["input"]:
        invalidate(a, start)
    if ORDER.index(a["stage"]) < ORDER.index(prev["stage"]):
        invalidate(a, a["stage"])
    if a["status"] != "已完成" and prev["acceptance"] == "已通过":
        invalidate(a, a["stage"])


def edit_step(a, key, patch):
    s = find(a["steps"], key)
    old = s.copy()
    vals = fields(patch, {"status", "acceptance", "note"})
    s.update(vals)
    choice(s["status"], STATUS + (("已跳过",) if key == "interaction" else ()))
    choice(s["acceptance"], ACCEPTANCE)
    if s["status"] == "已跳过":
        if not s["note"].strip():
            raise Invalid("请说明无需交互的原因。")
        s["acceptance"] = "未决"
    if s["acceptance"] == "已通过" and s["status"] != "已完成":
        if vals.get("acceptance") == "已通过":
            raise Invalid("工序完成后才能确认通过。")
        s["acceptance"] = "待复验"
    if old != s and (s["status"] in ("失败", "阻塞")
                     or old["status"] in ("已完成", "已跳过") and old["status"] != s["status"]
                     or s["acceptance"] in ("退回", "待复验")
                     or old["acceptance"] == "已通过" and s["acceptance"] != "已通过"):
        invalidate(a, key, skip_current=True)
    if s["acceptance"] == "退回" or s["status"] == "失败":
        a.update(stage=key, acceptance="退回", decision=s["note"])


class Board:
    def __init__(self, data, found, media, warnings):
        self.data, self.media, self.warnings = data, media, warnings
        self.changed = False
        self.unavailable = found.get("unavailable", False)
        self.jobs = {}
        self.reqs = {}
        self.bases = {}
        self.parents = {}
        for job in found["jobs"]:
            if job["id"] in self.jobs:
                continue
            job = pick(job, {"id", "title", "mode", "status", "updatedAt", "category", "module", "progress",
                             "summary", "note", "message", "evidence", "statusLabel", "issues", "createdAt"})
            job.setdefault("status", "未知")
            job["evidence"] = deepcopy(job.get("evidence", []))
            media.freeze(job["evidence"])
            self.jobs[job["id"]] = job
        for row in found["requirements"]:
            r = pick(row, REQ | {"id", "updatedAt"})
            r.update(source="catalog", actions=[action(deepcopy(a), "catalog") for a in row.get("actions", [])])
            r.setdefault("priority", "中")
            r.setdefault("project", "")
            r.setdefault("scene", "")
            self.bases.setdefault(r["id"], r)
        self.stale = set()
        for rid, record in data["requirements"].items():
            if rid not in self.bases and record["base"]["source"] == "catalog":
                self.stale.update(a["id"] for a in record["base"]["actions"])
            self.bases.setdefault(rid, record["base"])
        for rid, base in self.bases.items():
            record = data["requirements"].get(rid, {})
            r = dict(base, **record.get("patch", {}))
            r["actions"] = []
            self.reqs[rid] = r
            for source in base["actions"] + record.get("added", []):
                self.attach(r, source)
            for aid, edit in data["actions"].items():
                if edit["parent"] == rid and aid not in self.parents:
                    self.stale.add(aid)
                    self.attach(r, edit["base"])
        if self.stale:
            self.warnings.append("部分需求来源未找到，已保留本机上次记录，请核查。")

    def attach(self, r, base):
        aid = base["id"]
        if aid in self.parents:
            self.warnings.append("目录中存在重复动作，已合并计数。")
            return
        self.parents[aid] = r
        edit = self.data["actions"].get(aid)
        a = deepcopy(base)
        if edit:
            a.update(deepcopy(edit["patch"]))
            required_conditions(a, base)
        r["actions"].append(a)
        self.bind(a, base)
        if not edit:
            return
        old = edit["snapshot"]
        changed = changed_step(old, a)
        if a["acceptance"] == "已通过":
            try:
                self.require_ready(a)
            except Invalid:
                changed = changed or "review"
        if changed:
            invalidate(a, changed)
            if not self.unavailable:
                self.record(a, old, "recheck", "关联任务、输入或证据有变化")
                self.changed = True

    def bind(self, a, base):
        a["evidence"] = deepcopy(base["evidence"])
        a["issues"] = [i for i in a["issues"] if "jobId" not in i]
        self.media.freeze(a["evidence"])
        a["jobStates"] = {}
        for key in a["jobIds"]:
            job = self.jobs.get(key)
            a["jobStates"][key] = job["status"] if job else "未找到"
            if not job:
                self.warnings.append("部分关联任务未找到，请检查来源或解除关联。")
                continue
            a["evidence"].extend(dict(item, jobId=key) for item in job["evidence"])
            a["issues"].extend(dict(item, jobId=key) for item in job.get("issues", []))

    def saved(self, rid):
        return self.data["requirements"].setdefault(rid, dict(base=self.bases[rid], patch={}, added=[]))

    def record(self, a, old, op, note):
        rid = self.parents[a["id"]]["id"]
        saved = self.saved(rid)
        records = self.data["actions"]
        if a["id"] not in records:
            base = find(self.bases[rid]["actions"] + saved["added"], a["id"])
            records[a["id"]] = dict(parent=rid, base=base, patch={}, history=[])
        edit = records[a["id"]]
        a.update(version=old["version"] + 1, updatedAt=now())
        edit["history"].insert(0, dict(version=old["version"], at=a["updatedAt"], op=op, note=note,
                                       snapshot=old))
        edit["patch"].update({k: a[k] for k in EDITABLE if old[k] != a[k]})
        edit["snapshot"] = a

    def require_ready(self, a):
        if self.unavailable or a["id"] in self.stale:
            raise Invalid("资料尚未加载，无法验收。")
        if a["status"] != "已完成" or a["blocker"]:
            raise Invalid("请先解除阻塞并完成制作。")
        for s in a["steps"]:
            if s["id"] == "interaction" and s["status"] == "已跳过" and s["note"].strip():
                continue
            if s["status"] != "已完成" or s["acceptance"] != "已通过":
                raise Invalid(f"请先完成并验收「{s['title']}」。")
        for c in a["conditions"]:
            if c["acceptance"] != "已通过":
                raise Invalid(f"条件「{c['title']}」尚未通过。")
        for key, status in a["jobStates"].items():
            if self.jobs.get(key, {}).get("category") == "参考基准":
                continue
            if status not in ("done", "completed", "success", "已完成", "已导出", "有审片记录"):
                raise Invalid("关联任务缺失或未完成，请先核对。")
        groups = {}
        for item in a["evidence"]:
            key = item.get("jobId")
            if key and self.jobs[key].get("category") == "参考基准":
                continue
            if item["kind"] not in ("source", "ue", "skeleton") or item.get("compare") or item.get("reference"):
                continue
            public = self.media.public(item)
            if public["missing"]:
                raise Invalid("原片、骨骼或实机资料存在缺件，请核对。")
            if public["media"] == "video" and item["kind"] in ("source", "ue"):
                group = groups.setdefault((key, item.get("group")), {})
                group.setdefault(item["kind"], set()).add(item["_stamp"])
        if not any("source" in g and "ue" in g and len(g["source"] | g["ue"]) >= 2 for g in groups.values()):
            raise Invalid("需要同一组可用的原片和独立 UE 实机视频。")

    def update(self, p):
        op = text(p.get("op"), True)
        if op not in OPS or p.keys() - OPS[op] - {"op", "revision"}:
            raise Invalid("不支持此操作或字段。")
        if op == "createRequirement":
            rows = p.get("actions", [])
            if not isinstance(rows, list) or len(rows) > 256:
                raise Invalid("动作清单须为数组，每次最多 256 个。")
            r = dict(id=uid(), title=text(p.get("title"), True), project=text(p.get("project"), True),
                     scene=text(p.get("scene", "")), priority=choice(p.get("priority", "中"), ("高", "中", "低")),
                     actions=[new_action(a) for a in rows], source="user", updatedAt=now())
            self.reqs[r["id"]] = self.bases[r["id"]] = r
            self.saved(r["id"])
            return
        if op in ("updateRequirement", "addAction"):
            rid = text(p.get("requirementId"), True)
            r = find(self.reqs.values(), rid)
            saved = self.saved(rid)
            vals = {}
            if op == "addAction":
                a = new_action(pick(p, ACTION))
                saved["added"].append(a)
                r["actions"].append(a)
            else:
                vals = fields(p.get("patch"), REQ)
                if "priority" in vals:
                    choice(vals["priority"], ("高", "中", "低"))
            vals["updatedAt"] = now()
            saved["patch"].update(vals)
            r.update(vals)
            return
        aid = text(p.get("actionId"), True)
        if aid not in self.parents:
            raise Invalid("未找到相应动作。", 404)
        r = self.parents[aid]
        a = find(r["actions"], aid)
        old = deepcopy(a)
        note = text(p.get("note", ""), op in ("accept", "revoke", "reject", "restore", "recheck"))
        start = choice(p.get("fromStep", "capture"), ORDER)
        if op == "updateAction":
            edit_action(a, p.get("patch"), start)
        elif op == "updateStep":
            edit_step(a, p.get("stepId"), p.get("patch"))
        elif op == "addCondition":
            a["conditions"].append(dict(id=uid(), title=text(p.get("title"), True), acceptance="未决", note=""))
            if a["acceptance"] == "已通过":
                invalidate(a, "review")
        elif op == "updateCondition":
            c = find(a["conditions"], p.get("conditionId"))
            c["acceptance"] = choice(p.get("acceptance"), ACCEPTANCE)
            if "note" in p:
                c["note"] = note
            if c["acceptance"] != "已通过" and a["acceptance"] == "已通过":
                invalidate(a, "review")
        elif op in ("linkJob", "unlinkJob"):
            jid = text(p.get("jobId"), True)
            if op == "linkJob":
                if jid not in self.jobs:
                    raise Invalid("没有该任务，请刷新。", 404)
                if jid in a["jobIds"]:
                    raise Invalid("已经关联此任务。")
                a["jobIds"].append(jid)
            else:
                if jid not in a["jobIds"]:
                    raise Invalid("此动作没有关联该任务。")
                a["jobIds"].remove(jid)
            self.bind(a, {"evidence": [e for e in old["evidence"] if "jobId" not in e]})
            invalidate(a, "capture")
        elif op in ("restore", "recheck"):
            if op == "restore" or "version" in p:
                history = self.data["actions"].get(aid, {}).get("history", [])
                match = next((h for h in history if h["version"] == p.get("version")), None)
                if not match or type(p.get("version")) is not int:
                    raise Invalid("未找到该历史版本。", 404)
                a.update(deepcopy(pick(match["snapshot"], EDITABLE)))
                for base in self.bases[r["id"]]["actions"]:
                    if base["id"] == aid:
                        required_conditions(a, base)
                self.bind(a, {"evidence": [e for e in old["evidence"] if "jobId" not in e]})
                note = f"V{p['version']} · {note}"
            invalidate(a, start)
            a["stage"] = start
        elif op == "accept":
            self.require_ready(a)
            a.update(stage="review", acceptance="已通过", decision=note)
        elif op == "revoke":
            if a["acceptance"] != "已通过":
                raise Invalid("当前版本尚未通过。")
            a.update(acceptance="待复验", decision=note)
        elif op == "reject":
            invalidate(a, "review")
            a.update(acceptance="退回", decision=note)
        self.record(a, old, op, note)

    def public(self):
        def view(item, historical=False):
            return dict(item, evidence=[self.media.public(e, historical) for e in item["evidence"]])

        def current(a):
            edit = self.data["actions"].get(a["id"], {})
            history = [dict(h, snapshot=view(h["snapshot"], True)) for h in edit.get("history", [])]
            return dict(view(a), history=history)

        reqs = [dict(r, actions=[current(a) for a in r["actions"]]) for r in self.reqs.values()]
        jobs = [view(job) for job in self.jobs.values()]
        if self.media.missing:
            self.warnings.append(f"{len(self.media.missing)} 项资料缺失或不可读取。")
        return dict(revision=self.data["revision"], requirements=reqs, jobs=jobs,
                    warning=" ".join(dict.fromkeys(self.warnings)))
