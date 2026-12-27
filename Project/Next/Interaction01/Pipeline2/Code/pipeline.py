"""Interaction01 v1. Serial batch runner with one durable checkpoint per stage and camera."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks
import versions as dependencies
from checks import read, require, regular, sha, signature
from review import render

PROJECT = HERE.parents[1]
ROOT = HERE.parents[4]
PYTHON = ROOT/"FlowHMR/runtime/python.exe"
STEPS = ("hands", "vision", "transfer", "ue")
ENTRY = {"hands": PROJECT.parent/"Object01/Capture/Code/recognize.py",
         "vision": PROJECT/"Vision2/Code/solve.py", "transfer": PROJECT/"Transfer/Code/fit.py",
         "ue": PROJECT/"Runtime/Code/run.ps1"}
STAMP = {"engine": ROOT/"Hands/AutoHands8/Tools/near_game82.py",
         "worker": ROOT/"Tools/Desktop/UI01/worker.py"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write(path, obj):
    encoded = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(encoded)
        f.flush()
        os.fsync(f.fileno())
    Path(f.name).replace(path)


@contextmanager
def exclusive(out):
    # OS locks drop automatically even if the coordinator is killed.
    out.mkdir(parents=True, exist_ok=True)
    lock = out/".pipeline.lock"
    if lock.exists():
        regular(lock)
    with lock.open("a+b") as f:
        f.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("此批次已有进程运行") from exc
        yield


def code_version(step):
    entry = ENTRY["ue" if step == "play" else step]
    regular(entry)
    extra = [entry.with_name("run.py")] if entry.suffix==".ps1" else []
    keys = dependencies.modules(entry, extra)
    keys.update(dependencies.external(step,entry))
    if step == "hands":
        keys.update({k:sha(regular(p)) for k,p in STAMP.items()})
        keys["recognize"] = sha(entry)
    return keys


def command(step, job, out, dest, view=None):
    if step in ("ue","play"):
        return [shutil.which("pwsh") or "powershell.exe", "-NoProfile", "-NonInteractive",
                "-File", ENTRY["ue"], "-Clip", out/"transfer/clip.json",
                "-Out", dest] + (["-Play"] if step == "play" else [])
    cmd = [PYTHON, "-B", "-X", "utf8", ENTRY[step]]
    if step == "hands":
        cmd += [job.parent/view["video"], dest, "--quality","full"]
        if "hfov" in view:
            cmd += ["--fov",str(view["hfov"])]
        return cmd
    cmd += ["--job",job,"--hands",out/"hands"]
    if step == "transfer":
        cmd += ["--vision",out/"vision"]
    return cmd + ["--out",dest]


def execute(cmd, log):
    # No shell, sample-driven executable, camera side or event cue.
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    env.pop("PYTHONPATH", None)
    with log.open("xb") as f:
        return subprocess.run(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode


def hashes(out, files):
    return {item.relative_to(out).as_posix():sha(regular(item)) for item in files}


def outcome(step, dest, batch):
    """Return only validated paths. A rejection never becomes input to the next step."""
    if step in ("vision","transfer"):
        path = dest/("solve.json" if step=="vision" else "clip.json")
        if (dest/"rejected.json").exists():
            require(not any((dest/k).exists() for k in (path.name,"Performance.ahp","manifest.json")),
                    "同一阶段出现互相矛盾的拒绝与成功产物")
            path = dest/"rejected.json"
            reject = read(regular(path))
            status,reasons=checks.stage_result(reject)
            require(status=="rejected", "拒绝记录状态无效")
            return "rejected", reasons, [path]
        obj = read(regular(path))
        files = [path]
        if step=="vision":
            status, reasons = checks.vision(obj, batch.sources[0], len(batch.sources)==1, batch.display["hands"])
        else:
            ahp = dest/"Performance.ahp"
            status, reasons = checks.transfer(obj,ahp,batch.sources[0],batch.job,batch.names)
            if status!="rejected":
                files.append(ahp)
                checks.compare_clip(obj,batch.display["vision"])
        evidence=dest/"evidence.json"
        if status!="rejected":
            require(evidence.is_file(),"缺少阶段证据 evidence.json")
            if step=="transfer":
                require((dest/"manifest.json").is_file(), "缺少适配签名 manifest.json")
        if evidence.exists():
            files.append(regular(evidence))
        if step=="vision" and evidence.exists():
            checksheet=read(evidence)
            require(checksheet["job_sha256"]==batch.state["job_sha256"], "Vision 任务来源不一致")
            require(len(checksheet["views"])==len(batch.sources),"Vision 机位数不符")
            for i,view in enumerate(checksheet["views"]):
                expected = batch.state["stages"][f"hands/{i}"]["versions"]
                require(view["video"]==batch.sources[i]["sha256"] and
                        all(view[k]==expected[k] for k in ("engine","worker")) and
                        all(view[k]==v for k,v in batch.hand_signatures[i].items()),"Vision 手部来源不一致")
        if step=="transfer" and (dest/"manifest.json").exists():
            manifest = read(regular(dest/"manifest.json"))
            require(manifest["status"]==status and manifest["job"]==batch.state["job_sha256"]
                    and manifest["vision"]==sha(batch.out/"vision/solve.json") and
                    len(manifest["hands"])==len(batch.hand_signatures), "适配输入签名不匹配")
            versions=batch.state["stages"][step]["versions"]
            require(all(manifest["inputs"]["code"].get(k)==v for k,v in versions.items()
                        if k.endswith(".py")), "适配代码签名不一致")
            for i,view in enumerate(manifest["hands"]):
                require(view["view"]==i and all(view[k]==v for k,v in batch.hand_signatures[i].items()),
                        "适配手部来源不符")
            require(all(manifest["outputs"][f.name]==sha(f) for f in files), "适配产物签名不匹配")
            for name in ("Checks/summary.json","Checks/geometry.csv","Checks/world_points.npz"):
                item = dest/name
                if name in manifest["outputs"] or item.exists():
                    require(manifest["outputs"].get(name)==sha(regular(item)), "适配复核文件签名不符")
                    files.append(item)
            files.append(dest/"manifest.json")
        if status!="rejected":
            batch.display[step] = obj
        return status, reasons, files
    metadata = checks.runtime(dest, batch.sources[0], independent=step=="play")
    dependencies.playback_proof(dest,batch.state["stages"][step]["versions"])
    batch.display[step] = metadata
    files = [dest/name for name in ("UE.mp4","runtime.csv","UE-pose.bin")]
    for name in ("verified.json","manifest.json","frames.csv","bones.txt","Render.log","input.json","exit.json"):
        if (dest/name).is_file():
            files.append(dest/name)
    return "ok", [], files


class Batch:
    def __init__(self, args, run=execute):
        self.args, self.run = args, run
        self.path = args.job.absolute()
        self.out = args.out.absolute()
        self.reuse = args.reuse_hands.absolute() if args.reuse_hands else None
        self.checkpoint = self.out/".checkpoints.json"
        self.state = dict(version=1, pipelineVersion=2, status="running", until=args.until, startedAt=now(),
                          pipeline={name:sha(HERE/name) for name in ("pipeline.py","checks.py","versions.py","review.py","review.html","review.css","review.js")},
                          stages={}, reasons=[], review="Review.html")
        self.display = {"hands":[]}
        self.names = None
        self.hand_signatures = []
        self.sources = []
        self.job = {}
        self.active = "input"
        self.sequence = []

    def save(self):
        self.state["updatedAt"] = now()
        write(self.out/"pipeline.json",self.state)

    def begin(self):
        if self.checkpoint.exists():
            self.ledger = read(regular(self.checkpoint))
            require(self.ledger.get("version")==1 and self.ledger.get("kind")=="Interaction01",
                    "批次检查点格式错误")
        else:
            require(not any(p.name!=".pipeline.lock" for p in self.out.iterdir()),
                    "输出目录非空且没有本工具检查点，请指定独立批次")
            self.ledger = dict(kind="Interaction01",version=1,entries={})
            write(self.checkpoint,self.ledger)

    def archive(self, folder):
        if folder.exists():
            require(folder.is_dir() and folder.resolve()==folder and folder.is_relative_to(self.out),
                    "阶段目录存在链接或路径异常")
            past = self.out/"_history"/uuid.uuid4().hex/folder.relative_to(self.out)
            require(past.resolve()==past and past.is_relative_to(self.out), "历史目录路径异常")
            past.parent.mkdir(parents=True,exist_ok=True)
            folder.rename(past)

    def record(self, step, entry):
        self.state["stages"][step] = entry
        self.save()

    def step(self, step, view_index=None):
        self.active = step
        folder = self.out/step
        view = None
        src = None
        if step=="hands":
            view = self.job["views"][view_index]
            folder = folder/str(view_index)
            if self.reuse:
                src = self.reuse/str(view_index)
                if len(self.sources)==1 and (self.reuse/"run.json").is_file():
                    src = self.reuse
        key = folder.relative_to(self.out).as_posix()
        require(folder.resolve()==folder, "阶段路径含有链接")
        stage = dict(status="running",startedAt=now(),folder=key)
        self.record(key,stage)
        started = time.perf_counter()
        versions = code_version(step)
        stage["versions"] = versions
        if step=="hands":
            input_id = [self.sources[view_index]["sha256"],view.get("hfov")]
        else:
            input_id = [self.state["input"], self.sequence]
        fingerprint = signature([2,step,versions,input_id])
        entries = self.ledger["entries"]
        prev = entries.get(key)
        cached = prev and prev["key"]==fingerprint and prev.get("status") in ("ok","partial","rejected")
        require(prev or not folder.exists(), f"不接管既有阶段目录 {key}")
        if cached:
            stage["operation"] = "cached"
            if "log" in prev:
                stage["log"]=prev["log"]
            if src:
                prior,_,_ = checks.hands(src,self.sources[view_index],view,versions)
                for item in prior:
                    if item.name in ("Performance.ahp","Hands.npz"):
                        require(any(name.endswith("/"+item.name) and checksum==sha(item)
                                    for name,checksum in prev["files"].items()),"指定复用的骨骼与已封存批次不一致")
        else:
            if prev:
                self.archive(folder)
            entries[key] = dict(key=fingerprint,status="running")
            write(self.checkpoint,self.ledger)
            if src:
                stage["operation"]="imported"
                checks.import_hands(src,folder,self.sources[view_index],view,versions)
                exit_code = 0
            else:
                stage["operation"]="executed"
                logs = self.out/"logs"
                require(logs.resolve()==logs,"日志目录不能使用链接")
                logs.mkdir(exist_ok=True)
                log = logs/(key.replace("/","-")+"-"+uuid.uuid4().hex[:10]+".log")
                stage["log"] = log.relative_to(self.out).as_posix()
                self.save()
                exit_code = self.run(command(step,self.path,self.out,folder,view),log)
            stage["exit"] = exit_code
        if step=="hands":
            files, states, names = checks.hands(folder,self.sources[view_index],view,versions)
            require(self.names is None or self.names==names,"两机骨序不一致")
            self.names = names
            self.display["hands"].append(states)
            self.hand_signatures.append({k:sha(next(f for f in files if f.name==name))
                                         for k,name in (("hands","Hands.npz"),("ahp","Performance.ahp"))})
            status, reasons = "ok", []
        else:
            status,reasons,files = outcome(step,folder,self)
        if not cached:
            require(not exit_code or status=="rejected", f"{step} 退出码 {exit_code}，已保留日志")
        require(versions==code_version(step), f"{step} 核验期间代码或依赖发生变化")
        artifacts = hashes(self.out,files)
        if cached:
            require(prev["files"]==artifacts and prev["status"]==status, f"{key} 已封存产物与摘要不符，禁止复用")
        stage.update(key=fingerprint, status=status, reasons=reasons, files=artifacts,
                     seconds=round(time.perf_counter()-started,3), versions=versions)
        entries[key] = dict(stage)
        write(self.checkpoint,self.ledger)
        self.sequence.append(signature([fingerprint,artifacts]))
        self.state["reasons"] = list(dict.fromkeys(self.state["reasons"] + reasons))
        self.record(key,stage)
        print(key,status,stage["operation"],flush=True)
        return status

    def process(self):
        self.job,self.sources = checks.inputs(self.path)
        info = self.sources[0]
        identity = signature([self.job,self.sources])
        if self.ledger.get("input") not in (None,identity):
            raise FileExistsError("批次已绑定其他输入，请指定新批次，可显式复用同视频的 8.2 输出")
        self.ledger["input"] = identity
        write(self.checkpoint,self.ledger)
        self.state.update(input=identity,job_sha256=sha(self.path),sources=self.sources,
                          frames=info["frames"],fps=info["fps"])
        self.record("input",dict(status="ok"))
        for i in range(len(self.sources)):
            self.step("hands",i)
        self.record("hands",dict(status="ok",views=len(self.sources)))
        status="ok"
        steps = list(STEPS[1:STEPS.index(self.args.until)+1])
        if self.args.play:
            steps.append("play")
        for step in steps:
            result = self.step(step)
            if result=="rejected":
                return result
            if result=="partial":
                status="partial"
        return status

    def start(self):
        require(self.out.resolve()==self.out and self.out!=self.path.parent and
                not self.path.is_relative_to(self.out), "输出与输入目录冲突或使用了链接")
        with exclusive(self.out):
            self.begin()
            try:
                status = self.process()
                require(sha(self.path)==self.state["job_sha256"] and all(
                    sha(self.path.parent/v["video"])==s["sha256"]
                    for v,s in zip(self.job["views"],self.sources)), "任务或素材在处理期间已变化")
            except FileExistsError:
                raise
            except (KeyboardInterrupt,Exception) as error:
                status = "interrupted" if isinstance(error,KeyboardInterrupt) else "failed"
                key = next((k for k,v in self.state["stages"].items() if v["status"]=="running"),self.active)
                reason = f"{key} · {error or '执行中断'}"
                self.state["stages"].setdefault(key,{}).update(status=status,reasons=[reason])
                self.state["reasons"].append(reason)
                self.display.pop(self.active,None)
            self.state["status"] = status
            self.save()
            render(self.out,self.path,self.job,self.state,self.display)
            print(status,self.out/"Review.html",flush=True)
            return {"ok":0,"partial":0,"rejected":3,"interrupted":130,"failed":1}[status]


def arguments(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--until",choices=STEPS,default="ue")
    p.add_argument("--reuse-hands",type=Path)
    p.add_argument("--play",action="store_true",help="另跑一次独立时钟的按键测试")
    args=p.parse_args(argv)
    if args.play and args.until!="ue":
        p.error("--play 只可与 --until ue 一起使用")
    return args


if __name__=="__main__":
    try:
        sys.exit(Batch(arguments()).start())
    except Exception as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
