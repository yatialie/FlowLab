"""Offline form for creating new Interaction01 v1 jobs from local files."""
import base64
import ctypes
from datetime import datetime
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import sys
from threading import Lock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PIPE = HERE.parents[1]/"Pipeline/Code"
WORK = ROOT/"Results/Interaction01/Launcher"
DELIVERY = ROOT/"Deliveries/FlowLab-Interaction01"
sys.path.insert(0,str(PIPE))
import checks

NO_WINDOW = getattr(subprocess,"CREATE_NO_WINDOW",0)
STAGES = {"transfer":"动画适配","ue":"UE 原时钟回放"}
EDITIONS = {"Vision":PIPE, "Vision2":HERE.parents[1]/"Pipeline2/Code"}
DEFAULT_EDITION = "Vision2"
PAGES = {
    "overview": (("Review.html","index.html"), "总审片页尚未就绪，可直接打开本批审片。"),
    "register": (("结果录入.html","Record.html","Register.html"), "尚未找到结果录入页，生成的批次仍会保存在本机。"),
    "calibrate": (("双机标定.html","Calibration.html","Calibrate.html"), "尚未找到标定工具。可逐机填写标定，或导入已有任务 JSON。")
}


def argument_list(job, out, stage, edition=DEFAULT_EDITION):
    checks.require(stage in STAGES, "请选择运行范围")
    checks.require(edition in EDITIONS, "请选择有效的视觉版本")
    entry=checks.regular(EDITIONS[edition]/"pipeline.py")
    checks.regular(HERE.parents[1]/edition/"Code/solve.py")
    return [str(ROOT/"FlowHMR/runtime/python.exe"), "-B", "-X", "utf8", str(entry),
            "--job", str(job), "--out", str(out), "--until", stage]


def run_process(args, log):
    with log.open("xb") as stream:
        return subprocess.Popen(args,cwd=ROOT,shell=False,creationflags=NO_WINDOW,
                                stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT)


def form_html():
    source=(HERE/"launch.html").read_text(encoding="utf8")
    return source.replace("@@CSS@@",(HERE/"launch.css").read_text(encoding="utf8")).replace(
        "@@JS@@",(HERE/"launch.js").read_text(encoding="utf8"))


def first_frame(path, info):
    # Keep the image out of the filesystem. The pointer transform uses original dimensions.
    width, height = info["width"],info["height"]
    scale=min(1.,1600/max(width,height))
    size=f"{max(1,round(width*scale))}:{max(1,round(height*scale))}"
    data=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-v","error","-protocol_whitelist","file",
                         "-threads","1","-noautorotate","-i",str(path),"-map","0:v:0","-frames:v","1",
                         "-vf","scale="+size,"-threads","1","-vcodec","mjpeg","-q:v","2","-f","image2pipe","pipe:1"],
                        capture_output=True,creationflags=NO_WINDOW,timeout=60)
    checks.require(data.returncode==0 and data.stdout,"无法解码首帧，请换用可播放的 MP4")
    return "data:image/jpeg;base64,"+base64.b64encode(data.stdout).decode("ascii")


def require_video(path):
    checks.require(path.suffix.lower()==".mp4" and path.is_absolute() and not str(path).startswith("\\\\"),
                   "请选择本机 MP4 文件")
    return checks.regular(path)


def inspect_video(path, info=None):
    require_video(path)
    info=info or checks.media(path)
    checks.require(min(info["width"],info["height"])>=72 and 5<=info["fps"]<=120,
                   "8.2 需要宽高至少 72 像素、帧率 5 至 120 的固定帧率视频")
    return dict(token=secrets.token_hex(16),name=path.name,width=info["width"],height=info["height"],
                fps=info["fps"],frames=info["frames"],image=first_frame(path, info)), info


def import_task(path):
    checks.require(path.suffix.lower()==".json" and not str(path).startswith("\\\\"),"请选择本机任务 JSON")
    raw=checks.read(checks.regular(path))
    for v in raw.get("views",[]):
        name=v.get("video","")
        checks.require(name and Path(name).name==name and not any(c in name for c in ":/\\"),
                       "视频必须与 job.json 在同一目录")
        require_video(path.parent/name)
    task,sources=checks.inputs(path)
    return task, sources


def make_task(form, selected):
    checks.require(isinstance(form,dict) and set(form)=={"views","source","target"}, "表单内容不完整")
    checks.require(isinstance(form["views"],list) and len(form["views"]) in (1,2),"请选择一个或两个机位")
    records=[]
    views=[]
    for i,v in enumerate(form["views"]):
        checks.require(not set(v)-{"token","roi","hfov","pose"} and v.get("token") in selected,
                       f"请先选择机位 {i+1} 的视频")
        src,meta=selected[v["token"]]
        require_video(src)
        checks.require(checks.sha(src)==meta["sha256"],"视频在框选后有变化，请重新打开")
        roi=v.get("roi")
        checks.require(checks.vector(roi,4) and all(int(x)==x for x in roi) and min(roi[:2])>=0 and
                       min(roi[2:])>=6 and roi[0]+roi[2]<=meta["width"] and roi[1]+roi[3]<=meta["height"],
                       f"请在机位 {i+1} 的首帧框出道具，宽高至少 6 像素")
        view=dict(video=f"view-{i+1}.mp4",roi=list(map(int,roi)))
        stereo=len(form["views"])==2
        if stereo or "hfov" in v:
            angle=v.get("hfov")
            checks.require(checks.number(angle) and 10<=angle<=155, f"机位 {i+1} 的水平视场角须为 10–155 度")
            view["hfov"]=angle
        if stereo or "pose" in v:
            checks.require(checks.pose(v.get("pose")), f"请填写机位 {i+1} 的世界位置和单位四元数")
            view["pose"]=v["pose"]
        if i:
            first=records[0][1]
            checks.clock(meta,first)
            checks.require(meta["sha256"]!=first["sha256"] and abs(meta["fps"]-first["fps"])<1e-5,
                           "双机需要不同的同步视频和相同帧率")
            checks.require(math.dist(view["pose"][:3],views[0]["pose"][:3])>.1,
                           "双机标定位置不能重合")
        records.append((src,meta))
        views.append(view)
    for k in ("source","target"):
        checks.geometry(form[k],k=="target")
        keys={"shape","size_cm"}
        if k=="target":
            keys.add("color")
        checks.require(set(form[k])==keys, "道具只接受静态几何与目标颜色")
    return dict(version=1,views=views,source=form["source"],target=form["target"]),records


def save_new(task, records, root):
    """Create once, never edit an imported task or overwrite a different batch."""
    checks.require(root.resolve()==root,"输出目录不能使用链接")
    root.mkdir(parents=True,exist_ok=True)
    name=datetime.now().strftime("%Y%m%d-%H%M%S-")+secrets.token_hex(4)
    batch=root/name
    batch.mkdir(exist_ok=False)
    inputs=batch/"Input"
    inputs.mkdir()
    job=inputs/"job.json"
    for view,(src,meta) in zip(task["views"],records):
        dst=inputs/view["video"]
        checks.require(dst.parent==inputs and dst.resolve()==dst,"输入视频文件名无效")
        with require_video(src).open("rb") as source, dst.open("xb") as target:
            while block:=source.read(1024*1024):
                target.write(block)
        checks.require(checks.sha(dst)==meta["sha256"], "素材复制未通过校验，请重新选择")
    with job.open("x",encoding="utf-8") as f:
        json.dump(task,f,ensure_ascii=False,allow_nan=False,indent=2)
    return batch


class Session:
    """Only paths granted by the native picker can be consumed by a form."""
    def __init__(self, root=WORK/"Jobs", runner=run_process, picker=None, opener=os.startfile):
        self.root=root
        self.runner=runner
        self.picker=picker
        self.opener=opener
        self.lock=Lock()
        self.selected={}
        self.last=None
        self.process=None
        self.stage=None
        self.edition=DEFAULT_EDITION

    def choose(self, kind):
        checks.require(kind in ("video","job"),"文件类型无效")
        path=self.picker(kind)
        if not path:
            return None
        path=Path(path).absolute()
        if kind=="video":
            item,info=inspect_video(path)
            self.selected[item["token"]]=(path,info)
            return item
        job,sources=import_task(path)
        form={"source":job["source"],"target":job.get("target"),"views":[]}
        # New tasks use the current default. A saved launcher task retains its own route.
        batch=path.parent.parent
        if batch.parent==self.root and path==batch/"Input/job.json":
            saved=checks.read(checks.regular(batch/"launch.json"))
            checks.require(saved.get("edition") in EDITIONS, "原任务的视觉版本无法确认，请检查 launch.json")
            form["edition"]=saved["edition"]
            form["stage"]=saved["stage"] if saved.get("stage") in STAGES else "transfer"
        for v,info in zip(job["views"],sources):
            src=path.parent/v["video"]
            item,_=inspect_video(src,info)
            self.selected[item["token"]]=(src,info)
            item.update({k:v[k] for k in ("roi","pose","hfov") if k in v})
            form["views"].append(item)
        return form

    def create(self, form, stage, edition=DEFAULT_EDITION):
        checks.require(stage=="save" or stage in STAGES,"运行范围无效")
        checks.require(edition in EDITIONS, "视觉版本无效")
        checks.require(self.lock.acquire(blocking=False),"正在创建，请勿重复提交")
        try:
            checks.require(not self.process or self.process.poll() is not None,"上一批次仍在运行")
            task,records=make_task(form,self.selected)
            batch=save_new(task,records,self.root)
            with (batch/"launch.json").open("x",encoding="utf8") as f:
                json.dump(dict(edition=edition,stage=stage),f)
            self.last,self.stage,self.process,self.edition=batch,stage,None,edition
            if stage!="save":
                command=argument_list(batch/"Input/job.json",batch/"Result",stage,edition)
                self.process=self.runner(command,batch/"launcher.log")
            return self.status()
        finally:
            self.lock.release()

    def status(self):
        if not self.last:
            return None
        code=self.process.poll() if self.process else None
        running=bool(self.process and code is None)
        result=self.last/"Result"
        receipt=result/"pipeline.json"
        record={}
        if receipt.is_file():
            try:
                record=checks.read(checks.regular(receipt))
            except (ValueError,OSError):
                pass
        status="running" if running else "saved" if self.stage=="save" else record.get("status","failed")
        if not running and (status=="running" or (code and status in ("ok","partial"))):
            status="failed"
        step=next((k for k,v in record.get("stages",{}).items() if v["status"]=="running"),"")
        return dict(name=self.last.name, edition=self.edition, stage=self.stage, status=status, running=running, step=step,
                    review=not running and (result/"Review.html").is_file(),
                    reasons=list(dict.fromkeys(record.get("reasons",[]))))

    def open(self, kind):
        if kind in PAGES:
            names,message=PAGES[kind]
            for name in names:
                path=DELIVERY/name
                if path.is_file():
                    self.opener(str(checks.regular(path)))
                    return True
            raise ValueError(message)
        checks.require(self.last and kind in ("review","folder"),"没有可打开的结果")
        target=self.last
        if kind=="review":
            checks.require(self.status()["review"],"审片页尚未生成")
            target=checks.regular(target/"Result/Review.html")
        checks.require(target.resolve()==target and target.is_relative_to(self.root),"结果路径无效")
        self.opener(str(target))
        return True


class Bridge:
    def __init__(self, session):
        self._session=session

    def invoke(self, action, argument):
        try:
            s=self._session
            if action=="choose":
                value=s.choose(argument)
            elif action=="create":
                value=s.create(argument["form"],argument["stage"],argument.get("edition",DEFAULT_EDITION))
            elif action=="status":
                value=s.status()
            elif action=="open":
                value=s.open(argument)
            else:
                raise ValueError("不支持的操作")
            return {"ok":True,"value":value}
        except (KeyError,TypeError,AttributeError,IndexError,ZeroDivisionError):
            return {"ok":False,"message":"格式不符合任务协议，请核对视频、标定和尺寸。"}
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            return {"ok":False,"message":str(exc)}


def start(session, hidden=False, ready=None):
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"]="--disable-gpu --disable-background-networking --disable-sync"
    import webview
    webview.settings["ALLOW_FILE_URLS"]=False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"]=False
    webview.settings["SHOW_DEFAULT_MENUS"]=False
    window=webview.create_window("FlowLab · 交互动画",html=form_html(),js_api=Bridge(session),
                                 width=1136,height=770,min_size=(860,590),hidden=hidden,focus=not hidden,
                                 background_color="#14171b",text_select=True)
    def choose(kind):
        filters=("MP4 (*.mp4)",) if kind=="video" else ("JSON (*.json)",)
        paths=window.create_file_dialog(webview.FileDialog.OPEN,file_types=filters,allow_multiple=False)
        return paths[0] if paths else None
    if session.picker is None:
        session.picker=choose
    webview.start(func=ready,args=(window,),gui="edgechromium",private_mode=True,http_server=False)


if __name__=="__main__":
    if sys.argv[1:]==["--check"]:
        from smoke import main
        sys.exit(main())
    try:
        start(Session())
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(0,"无法启动，检查本机 WebView2 和 FlowLab 运行环境。\n"+str(exc),
                                       "FlowLab · 交互动画",16)
