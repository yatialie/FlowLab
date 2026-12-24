"""Installed edition. Only registered by the public launcher with its private runtime."""
import json
import os
import re
import subprocess
import threading
import uuid
from pathlib import Path
from flask import Blueprint,abort,request,jsonify,redirect,send_file,Response
from urllib.parse import urlsplit
from UI04 import VERSION

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
STORE=ROOT.parent/"Captures"
FILES={"preview.mp4","motion.csv","motion.glb","motion.npz","summary.json"}

def attach(app):
    ui=Blueprint("quick",__name__,url_prefix="/quick")
    lock=threading.Lock()
    @app.before_request
    def landing():
        if request.path in ("/hands/jobs","/hands/ue/jobs") and request.method=="POST":
            return jsonify(error="安装版请使用快速动捕，未安装研究用模型和 UE 资源。"),409
        if request.path=="/" and request.args.get("studio")!="1":
            return redirect("/quick/")
    @app.after_request
    def return_button(response):
        if request.path=="/" and request.args.get("studio")=="1" and response.mimetype=="text/html":
            response.direct_passthrough=False
            text=response.get_data(as_text=True)
            text=text.replace("</head>",'<style>#fbTools,#flHands,#flLidar{display:none!important}</style></head>')
            text=text.replace("</body>",'<a style="position:fixed;right:18px;bottom:16px;background:#106654;color:white;padding:9px 14px;z-index:9999;border-radius:8px" href="/quick/">返回快速动捕</a></body>')
            response.set_data(text)
        return response
    @ui.before_request
    def local_only():
        if (request.remote_addr not in ("127.0.0.1","::1") or
            urlsplit("//"+request.host).hostname not in ("localhost","127.0.0.1","::1") or
            request.headers.get("Sec-Fetch-Site") in ("cross-site","same-site") or
            request.headers.get("Origin",request.host_url.rstrip("/"))!=request.host_url.rstrip("/") or
            (request.method=="POST" and request.headers.get("X-FlowLab-UI")!="1")):
            abort(403)
    def folder(k):
        if not re.fullmatch("[0-9a-f]{32}",k):abort(404)
        d=STORE/k
        if d.resolve().parent!=STORE.resolve() or not d.is_dir():abort(404)
        return d
    @ui.get("/")
    def page():
        return Response((HERE/"index.html").read_text(encoding="utf8").replace("{{VERSION}}",VERSION),
                 mimetype="text/html",headers={"Cache-Control":"no-store","X-Frame-Options":"DENY"})
    def process(d):
        try:
            with (d/"diagnostic.log").open("wb") as log:
                code=subprocess.call([str(ROOT/"FlowHMR/runtime/python.exe"),"-I","-B",str(HERE/"worker.py"),str(d)],
                    cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            if code or not (d/"summary.json").is_file():
                (d/"failed").touch()
        except OSError:
            (d/"failed").touch()
        finally:
            lock.release()
    @ui.post("/run")
    def run():
        if not request.content_length or request.content_length>1024**3:abort(413)
        if not lock.acquire(False):return jsonify(error="已有任务运行中。"),409
        ok=False
        try:
            src=request.files.get("source")
            second=request.files.get("second")
            if not src or request.form.get("mode") not in ("hands","body"):abort(400)
            d=STORE/uuid.uuid4().hex
            d.mkdir(parents=True)
            phone=src.filename.lower().endswith(".zip")
            mode="hands" if phone else request.form["mode"]
            src.save(d/("input.zip" if phone else "input.mp4"))
            if second and mode=="hands":second.save(d/"secondary.mp4")
            (d/"mode.txt").write_text(mode,encoding="ascii")
            threading.Thread(target=process,args=(d,),daemon=True).start()
            ok=True
            return jsonify(id=d.name)
        finally:
            if not ok:lock.release()
    def state(d):
        for name in ["summary.json","progress.json"]:
            try:
                info=json.loads((d/name).read_text(encoding="utf8"))
                if (d/"failed").exists() and not info.get("error"):info["error"]="处理失败，请查看结果目录的诊断文件。"
                return info
            except (OSError,ValueError):pass
        return {"progress":0,"text":"正在启动本地识别…","error":"未能启动" if (d/"failed").exists() else ""}
    @ui.get("/status/<k>")
    def status(k):return jsonify(state(folder(k)))
    @ui.get("/recent")
    def recent():
        dirs=sorted(STORE.glob("*/summary.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        return jsonify([dict(state(folder(p.parent.name)),id=p.parent.name) for p in dirs[:12] if re.fullmatch("[0-9a-f]{32}",p.parent.name)])
    @ui.get("/file/<k>/<name>")
    def file(k,name):
        d=folder(k)
        if name not in FILES or not (d/name).is_file() or (d/name).resolve().parent!=d.resolve():abort(404)
        return send_file(d/name,as_attachment=name!="preview.mp4",conditional=True)
    @ui.post("/open/<k>")
    def open_folder(k):
        os.startfile(folder(k))
        return jsonify(ok=True)
    app.register_blueprint(ui)
