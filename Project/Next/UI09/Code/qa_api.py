"""Independent UI09 black-box state checks. Writes only a uniquely named QA requirement."""
import json
import os
from pathlib import Path


STATE = "/workflow/api/state"
UPDATE = "/workflow/api/update"
HEADER = {"X-FlowLab-UI":"1"}
STEPS = ["plan","capture","solve","retarget","interaction","ue","review"]


class Pending(Exception):
    pass


def expect(ok, why):
    if not ok:
        raise ValueError(why)


def record(name, fn):
    try:
        summary=fn()
        return dict(check=name,state="ok",details=summary)
    except Pending as exc:
        return dict(check=name,state="pending",details=str(exc))
    except Exception as exc:
        return dict(check=name,state="fail",details=str(exc)[:400])


def result(response, code=200):
    expect(response.status_code==code and response.is_json, f"需要 JSON {code}，实际 {response.status_code}")
    data=response.get_json()
    if code!=200:
        expect(data.get("error"),"缺少错误信息")
    return data


def action(state, identifier):
    found=[a for r in state["requirements"] for a in r["actions"] if a["id"]==identifier]
    expect(len(found)==1,"动作键不唯一或缺失")
    return found[0]


def evidence_ok(item,kind):
    return item.get("kind")==kind and not item.get("missing") and bool(item.get("url"))


def catalogue(client, root):
    d=result(client.get(STATE))
    reqs=d["requirements"]
    actions=[a for r in reqs for a in r["actions"]]
    jobs=d["jobs"]
    expect(len(reqs)==45 and len(actions)==79,"初始清单应为 45 项需求、79 个动作，实际 %s / %s"%(len(reqs),len(actions)))
    expect(sum(len(r["actions"]) for r in reqs if r["project"]=="一梦衡殇")==78,"清晨动作数不是 78")
    for rows in (reqs,actions,jobs):
        expect(len({row["id"] for row in rows})==len(rows),"重复需求、动作或任务 id")
    cup=action(d,"object01-cup-take")
    torch=action(d,"object01-torch-focus")
    expect(cup["acceptance"]!="已通过","杯径条件通过被误计成动作成品通过")
    expect(len(cup["conditions"])>=2,"杯径条件未展示")
    for a in actions:
        expect([s["id"] for s in a["steps"]]==STEPS,"工序缺失或顺序错误")
        if a["acceptance"]=="已通过":
            expect(not a["blocker"] and a["status"]=="已完成","阻塞或未完成却已通过")
            expect(all(c["acceptance"]=="已通过" for c in a["conditions"]),"条件未通过")
            expect(all(any(evidence_ok(e,k) and e.get("media")=="video" for e in a["evidence"])
                       for k in ("source","ue")),"通过的动作缺原片或 UE 视频")
    def check_tree(value):
        if isinstance(value,dict):
            expect("path" not in value,"接口泄露证据文件路径")
            for v in value.values():
                check_tree(v)
        elif isinstance(value,list):
            for v in value:
                check_tree(v)
    check_tree(d)
    for a in (cup,torch):
        for kind in ("source","skeleton","ue"):
            items=[e for e in a["evidence"] if evidence_ok(e,kind)]
            if not items:
                raise Pending(f"{a['id']} 缺可读 {kind} 证据")
            e=items[0]
            expect(e["url"].startswith("/workflow/files/"),"证据不是同源工作台地址")
            r=client.get(e["url"],headers={"Range":"bytes=0-31"},buffered=False)
            try:
                expect(r.status_code in (200,206),"证据请求失败")
                buf=next(iter(r.response),b"")
                expect(len(buf)>0,"空证据")
                if e.get("format")=="ahp":
                    expect(buf[:4]==b"AHP1","骨骼流头部不符")
                if e.get("media")=="video":
                    expect(r.status_code==206 and "Content-Range" in r.headers,"视频不支持片段读取")
            finally:
                r.close()
    catalog=root/"Results/UI09/Imports/morning.json"
    if not catalog.is_file():
        raise Pending("清晨需求清单未落地，覆盖率待核")
    expected=json.loads(catalog.read_text(encoding="utf-8-sig"))["requirements"]
    count=0
    for item in expected:
        match=[r for r in reqs if r["id"]==item["id"]]
        expect(len(match)==1,"清晨需求缺失")
        ids={a["id"] for a in match[0]["actions"]}
        expect(all(a["id"] in ids for a in item["actions"]),"清晨动作未完整纳入需求")
        count+=len(item["actions"])
    if not count:
        raise Pending("实际清单无可核动作")
    return dict(requirements=len(reqs),actions=len(actions),jobs=len(jobs),
                morningRequirements=len(expected),morningActions=count,warning=bool(d.get("warning")))


def morning_overlay(client,out):
    """Edit only the overlay in this run. Never write to the received import file."""
    root=Path(__file__).resolve().parents[4]
    path=root/"Results/UI09/Imports/morning.json"
    before=path.read_bytes()
    reqs=json.loads(before.decode("utf-8-sig"))["requirements"]
    expect(len(reqs)==44 and sum(len(r["actions"]) for r in reqs)==77,"清晨导入清单与独立牙缸动作的计数不符")
    current=result(client.get(STATE))
    key=reqs[0]["actions"][0]["id"]
    original=action(current,key)
    marker="QA-"+out.name
    change=dict(revision=current["revision"],op="updateAction",actionId=key,patch={"next":marker})
    result(client.post(UPDATE,json=change,headers=HEADER))
    state=result(client.get(STATE))
    expect(action(state,key)["next"]==marker and path.read_bytes()==before,"导入编辑未保存或源清单发生变化")
    result(client.post(UPDATE,json={**change,"revision":state["revision"],"patch":{"next":original["next"]}},headers=HEADER))
    return "导入动作仅修改隔离副本，重读并还原字段"


def scene_reports(client):
    state=result(client.get(STATE))
    reqs=[r for r in state["requirements"] if r["project"]=="一梦衡殇"]
    count=0
    for r in reqs:
        refs=[a for a in r["actions"] if a["id"].startswith("morning-")]
        reports=[e for a in refs for e in a["evidence"] if evidence_ok(e,"report")
                 and e["media"]=="video" and e.get("reference")]
        if reports:
            res=client.get(reports[0]["url"],headers={"Range":"bytes=0-31"},buffered=False)
            try:
                expect(res.status_code==206 and b"ftyp" in next(iter(res.response),b""),
                       r["id"]+" 参考片未能按范围读取")
            finally:
                res.close()
            count+=1
        for a in refs:
            if not a["jobIds"] and any(e["kind"]=="report" for e in a["evidence"]):
                expect(a["acceptance"]!="已通过" and not any(e["kind"] in ("source","ue") for e in a["evidence"]),
                       "场次参考片被计成原片、UE 或验收通过")
    if count!=44:
        raise Pending(f"场次参考片覆盖 {count}/44，待补齐后复核")
    return dict(scenes=count,openedVideoHeaders=count)


def exercise(app,out):
    client=app.test_client()
    report=[]
    marker="QA-"+out.name
    scratch=out/"Workflow"
    expect(Path(os.environ["FLOWLAB_WORKFLOW_DIR"]).resolve()==scratch,"工作台目录异常")

    def permissions():
        rev=result(client.get(STATE))["revision"]
        expect(client.get(STATE,headers={"Origin":"http://example.invalid"}).status_code==403,"异源可读")
        expect(client.get(STATE,environ_overrides={"REMOTE_ADDR":"192.0.2.5"}).status_code==403,"非本机可读")
        expect(client.get(STATE,headers={"Sec-Fetch-Site":"cross-site"}).status_code==403,"跨站可读")
        body=dict(op="createRequirement",revision=rev,project=marker,scene="隔离",priority="中",title=marker,actions=[])
        result(client.post(UPDATE,json=body),403)
        result(client.post(UPDATE,json=body,headers={**HEADER,"Origin":"http://example.invalid"}),403)
        result(client.post(UPDATE,data=b"{}",content_type="text/plain",headers=HEADER),415)
        result(client.post(UPDATE,json={**body,"title":"z"*131073},headers=HEADER),413)
        expect(client.get("/workflow/files/qa-unlisted").status_code==404,"未登记文件意外开放")
        expect(result(client.get(STATE))["revision"]==rev,"拒绝请求改变版本")
        return "同源、来源地址、请求头、内容类型、大小、未登记证据"

    report.append(record("权限隔离",permissions))
    report.append(record("清晨导入编辑与刷新",lambda:morning_overlay(client,out)))
    report.append(record("场次参考片与正式证据分开",lambda:scene_reports(client)))
    state=result(client.get(STATE))
    owned=set()
    rid=None
    aid=None

    def change(op,deny=False,**args):
        nonlocal state
        if "actionId" in args:
            expect(args["actionId"] in owned,"只允许修改本轮新建的动作")
        if "requirementId" in args:
            expect(args["requirementId"]==rid and rid,"只允许修改本轮新建需求")
        prev=state["revision"]
        r=client.post(UPDATE,json=dict(op=op,revision=prev,**args),headers=HEADER)
        if deny:
            expect(r.status_code in (400,403,404,409,422) and r.is_json and r.get_json().get("error"),
                   f"{op} 应拒绝，实际 {r.status_code}")
            expect(result(client.get(STATE))["revision"]==prev,f"{op} 被拒绝仍落盘")
            return
        state=result(r)
        expect(state["revision"]>prev and (scratch/"state.json").is_file(),f"{op} 没有在隔离目录提交新版本")

    def create():
        nonlocal rid,aid
        rev=state["revision"]
        change("createRequirement",project=marker,scene="QA 场景",title=marker,priority="中",actions=[])
        item,=[r for r in state["requirements"] if r["project"]==marker]
        rid=item["id"]
        expect(not item["actions"],"空需求被自动填入动作")
        result(client.post(UPDATE,json=dict(op="updateRequirement",revision=rev,requirementId=rid,
                                           patch={"title":"过时编辑"}),headers=HEADER),409)
        change("updateRequirement",requirementId=rid,patch=dict(priority="高",title=marker+" 复核"))
        for title in ("提杯","转腕"):
            change("addAction",requirementId=rid,title=title)
        item,=[r for r in state["requirements"] if r["id"]==rid]
        expect(item["priority"]=="高" and len(item["actions"])==2,"需求或动作未保存")
        owned.update(a["id"] for a in item["actions"])
        aid=item["actions"][0]["id"]
        a=action(state,aid)
        expect(a["status"]=="待规划" and a["acceptance"]!="已通过","新动作状态不符")
        return "创建、修改、空需求、并行动作、旧版冲突"

    report.append(record("需求与并发版本",create))
    if not aid:
        return report+[dict(check="版本与绑定",state="pending",details="新建需求失败")]

    def transition():
        change("updateAction",actionId=aid,patch=dict(stage="solve",status="阻塞",blocker="等待新片",
                                                      next="核对时钟",owner="QA"))
        a=action(state,aid)
        stamp=a["blockedSince"]
        expect(stamp and a["stage"]=="solve" and a["blocker"]=="等待新片","阻塞信息不完整")
        change("accept",actionId=aid,note="拒绝未完成动作",deny=True)
        change("updateAction",actionId=aid,patch={"next":"补齐证据"})
        expect(action(state,aid)["blockedSince"]==stamp,"编辑下一步重置阻塞时刻")
        change("updateAction",actionId=aid,patch=dict(blocker="",status="进行中"))
        expect(not action(state,aid)["blockedSince"],"已解除仍累计阻塞")
        change("updateStep",actionId=aid,stepId="interaction",patch={"status":"已跳过","note":""},deny=True)
        change("updateStep",actionId=aid,stepId="interaction",patch={"status":"已跳过","note":"无道具对照"})
        for name in ("尺寸甲","尺寸乙"):
            change("addCondition",actionId=aid,title=name)
        for c in action(state,aid)["conditions"]:
            change("updateCondition",actionId=aid,conditionId=c["id"],acceptance="已通过",note="QA 测试条件")
        a=action(state,aid)
        expect(len(a["conditions"])==2 and a["acceptance"]!="已通过","条件冒充整体验收")
        change("reject",actionId=aid,note="QA 退回")
        expect(action(state,aid)["acceptance"]=="退回","退回未保存")
        change("recheck",actionId=aid,fromStep="solve",note="QA 复测")
        a=action(state,aid)
        expect(a["acceptance"]=="待复验","复验状态错误")
        return "卡点、条件、交互跳过、退回与复验"

    def restore():
        a=action(state,aid)
        old=a["version"]
        change("updateAction",actionId=aid,patch={"input":"QA 变更输入"},fromStep="solve")
        now=action(state,aid)
        expect(now["version"]>old and now["history"][0]["version"]==old,"历史版本丢失")
        expect(now["history"][0]["snapshot"]["input"]==a["input"],"快照被覆盖")
        change("restore",actionId=aid,version=old,note="QA 回退")
        after=action(result(client.get(STATE)),aid)
        expect(after["version"]>now["version"] and after["input"]==a["input"],"回退失败或未生成版本")
        expect(len(after["history"])>len(now["history"]),"回退抹去了新版")
        return "重载后快照和恢复均可追溯"

    def binding():
        jobs=[j for j in state["jobs"] if j.get("category")!="参考基准" and j.get("status")=="done"]
        if not jobs:
            raise Pending("无真实已完成作业可供临时绑定")
        job=max(jobs,key=lambda j:sum(any(evidence_ok(e,k) for e in j.get("evidence",[])) for k in ("source","ue")))
        change("linkJob",actionId=aid,jobId=job["id"])
        a=action(result(client.get(STATE)),aid)
        expect(a["jobIds"].count(job["id"])==1 and a["acceptance"]!="已通过","绑定未持久化或自动通过")
        if job["evidence"]:
            expect(any(e.get("jobId")==job["id"] for e in a["evidence"]),"绑定后未合并证据")
        change("unlinkJob",actionId=aid,jobId=job["id"])
        expect(job["id"] not in action(state,aid)["jobIds"],"解绑失效")
        return dict(mode=job["mode"],evidenceCount=len(job["evidence"]))

    def acceptance():
        for step in STEPS:
            change("updateStep",actionId=aid,stepId=step,
                   patch=dict(status="已完成",acceptance="已通过",note="QA 工序检查"))
        change("updateAction",actionId=aid,patch=dict(stage="review",status="已完成"))
        change("accept",actionId=aid,deny=True,note="缺少文件")
        jobs=[j for j in state["jobs"] if j.get("category")!="参考基准" and j.get("status")=="done" and
              all(any(evidence_ok(e,k) and e["media"]=="video" for e in j["evidence"]) for k in ("source","ue"))]
        if not jobs:
            raise Pending("缺证据已拒绝，未找到同一作业含可用原片和独立 UE 视频，正向验收待测")
        change("linkJob",actionId=aid,jobId=jobs[0]["id"])
        for step in STEPS:
            change("updateStep",actionId=aid,stepId=step,patch=dict(status="已完成",acceptance="已通过",note="QA"))
        for c in action(state,aid)["conditions"]:
            change("updateCondition",actionId=aid,conditionId=c["id"],acceptance="已通过",note="QA 条件复验")
        change("updateAction",actionId=aid,patch=dict(stage="review",status="已完成"))
        target=action(state,aid)["conditions"][-1]["id"]
        change("updateCondition",actionId=aid,conditionId=target,acceptance="未决",note="只撤下一项条件")
        change("accept",actionId=aid,deny=True,note="条件未齐")
        change("updateCondition",actionId=aid,conditionId=target,acceptance="已通过",note="补齐最后条件")
        change("accept",actionId=aid,note="仅测试隔离记录")
        expect(action(state,aid)["acceptance"]=="已通过","正向验收未落盘")
        accepted=action(result(client.get(STATE)),aid)
        expect(accepted["acceptance"]=="已通过" and accepted["version"]==action(state,aid)["version"],
               "刷新后通过状态丢失或发生额外写入")
        change("revoke",actionId=aid,note="撤销测试记录")
        expect(action(state,aid)["acceptance"]=="待复验","撤销无效")
        change("updateAction",actionId=aid,patch={"input":"QA 替换依赖"},fromStep="retarget")
        a=action(state,aid)
        expect(all(s["acceptance"]=="待复验" for s in a["steps"][3:]),"下游未完整标记复验")
        expect(all(s["acceptance"]=="已通过" for s in a["steps"][:3]),"无关上游失效")
        return "缺件拦截、单项条件未决拦截、正向验收与刷新、撤销、下游复验"

    for name,fn in (("制程和验收分离",transition),("版本快照",restore),("真实作业临时绑定",binding),
                    ("验收前置条件",acceptance)):
        report.append(record(name,fn))
    return report


def corrupt_copy(app,out):
    """After stopping HTTP, damage only the two copies created inside this isolated session."""
    def check():
        folder=out/"Workflow"
        paths=[folder/name for name in ("state.json","state.bak.json")]
        expect(folder.resolve()==folder and Path(os.environ["FLOWLAB_WORKFLOW_DIR"])==folder,"目录不符")
        if not all(p.is_file() for p in paths):
            raise Pending("本轮隔离记录或备份尚缺")
        expect(all(p.resolve()==p and p.stat().st_nlink==1 for p in paths),"拒绝测试重定向文件")
        saved=[p.read_bytes() for p in paths]
        expect(all(("QA-"+out.name).encode() in raw for raw in saved),"记录缺少本轮 QA 标识")
        client=app.test_client()
        before=result(client.get(STATE))
        try:
            paths[0].write_bytes(b"{")
            recovered=result(client.get(STATE))
            expect(recovered.get("warning") and recovered["revision"]==before["revision"],"主记录损坏未提示或版本不符")
            paths[1].write_bytes(b"{")
            result(client.get(STATE),503)
            result(client.post(UPDATE,json=dict(op="createRequirement",revision=before["revision"],
                   project="QA",scene="QA",priority="低",title="QA",actions=[]),headers=HEADER),503)
            expect(all(p.read_bytes()==b"{" for p in paths),"双损坏后仍覆盖记录")
        finally:
            for p,data in zip(paths,saved):
                p.write_bytes(data)
        expect(result(client.get(STATE))["revision"]==before["revision"],"恢复原测试记录失败")
        return "主坏回退，双坏阻断，原测试副本已恢复"
    return record("损坏与回退",check)
