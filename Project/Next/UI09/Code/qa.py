"""UI09 isolated QA. The default run checks tooling only. Never connect to a running desktop."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback

CODE = Path(__file__).resolve().parent
ROOT = CODE.parents[3]
DESKTOP = ROOT / "Tools/Desktop"
HOST = ROOT / "FlowHMR"
BASE = ROOT / "Results/UI09/Test/QA"
sys.path.insert(0, str(CODE))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def inputs():
    files=[DESKTOP/"sitecustomize.py",*sorted((DESKTOP/"UI09").glob("*")),
           *sorted(CODE.glob("qa*.*")),*sorted((ROOT/"Results/UI09/Imports").glob("*.json"))]
    return {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files if p.is_file()}


def private(path, root):
    p = Path(path)
    return p.absolute() == p.resolve() and p.resolve().is_relative_to(root)


def new_run(mode):
    require(private(BASE, ROOT), "QA 根目录存在重定向")
    BASE.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(tempfile.mkdtemp(prefix=f"{stamp}-{mode}-",dir=BASE))
    require(private(out, BASE) and out.parent == BASE and not any(out.iterdir()), "非全新 QA 目录")
    for folder in ("Workflow","Cache","Chrome","BodyJobs","Screens"):
        (out/folder).mkdir()
    return out


def tools_env(out):
    env = {k:v for k,v in os.environ.items() if not k.startswith(("FLOWLAB_", "FLOWHMR_"))}
    cache = Path(env["LOCALAPPDATA"])/"npm-cache/_npx"
    if not env.get("PLAYWRIGHT_CORE"):
        pattern = ("*/node_modules/@forgeax/engine-sdk/sdk/.forgeax/cli-runtime/node_modules/"
                   ".pnpm/playwright-core@*/node_modules/playwright-core/package.json")
        candidates = sorted(cache.glob(pattern))
        if candidates:
            env["PLAYWRIGHT_CORE"] = str(candidates[-1].parent)
    chrome = Path(env.get("CHROME_PATH",r"C:\Program Files\Google\Chrome\Application\chrome.exe"))
    require(chrome.is_file() and shutil.which("node"), "本机 Chrome 或 Node 缺失")
    env.update(CHROME_PATH=str(chrome), TEMP=str(out/"Cache"), TMP=str(out/"Cache"),
               TMPDIR=str(out/"Cache"), PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",
               FLOWLAB_WORKFLOW_DIR=str(out/"Workflow"), FLOWLAB_BODY="Lab52",
               FLOWLAB_DESKTOP="1", FLOWLAB_UI="1", CUDA_VISIBLE_DEVICES="-1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", XDG_CACHE_HOME=str(out/"Cache"),
               MPLCONFIGDIR=str(out/"Cache/mpl"), TORCH_HOME=str(out/"Cache/torch"))
    return env


def audit_guard(out, blocked, node):
    """A second boundary if a desktop route ignores the temporary directory."""
    def check_write(path, event):
        if isinstance(path, int) or path is None:
            return
        p = Path(os.fsdecode(path))
        if str(p).upper() == "NUL":
            return
        if not private(p, out):
            blocked.append(dict(operation=event, name=p.name))
            raise PermissionError("QA 禁止写到本轮目录外")

    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            if (mode and any(c in mode for c in "wax+")) or flags & (os.O_CREAT|os.O_TRUNC|os.O_WRONLY|os.O_RDWR):
                check_write(path, event)
        elif event in ("os.remove","os.rmdir","os.chmod","os.utime","os.truncate","os.chown"):
            check_write(args[0],event)
        elif event == "os.mkdir" and not Path(os.fsdecode(args[0])).is_dir():
            check_write(args[0],event)
        elif event in ("os.link","os.symlink","os.rename"):
            check_write(args[0],event)
            check_write(args[1],event)
        elif event == "subprocess.Popen":
            if not (threading.current_thread() == threading.main_thread() and args[0] and Path(args[0])==node
                    and str(CODE/"qa_browser.cjs") in args[1]):
                blocked.append(dict(operation=event, name=Path(args[0] or "unlisted").name))
                raise PermissionError("QA 禁止启动外部工作进程")
        elif event in ("os.startfile","os.system"):
            raise PermissionError("QA 禁止启动外部程序")
        elif event == "socket.connect":
            if not isinstance(args[1],tuple) or args[1][0] not in ("127.0.0.1","::1"):
                raise PermissionError("QA 禁止外部连接")
    sys.addaudithook(hook)


def load(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def desktop(out):
    require(Path(sys.executable).resolve().parent==HOST/"runtime", "必须用自带 Python")
    require(Path(os.environ["FLOWLAB_WORKFLOW_DIR"])==out/"Workflow", "工作台未隔离")
    os.chdir(HOST)
    sys.path[:0] = [str(DESKTOP),str(HOST)]
    sys.argv = [str(HOST/"app.py"),"--host","127.0.0.1","--port","0","--device","cpu",
                "--work_dir",str(out/"BodyJobs")]
    from UI04 import VERSION
    os.environ["FLOWLAB_PAIR_VERSION"] = VERSION
    # Reuse the same registration hook as 01. Do not run main(), restore old jobs or start a worker.
    load("_qa_desktop_hook",DESKTOP/"sitecustomize.py")
    server = load("flowhmr_web_server",HOST/"tools/web/server.py")
    server.ARGS = server.parse_args()
    server.INSPECTION = server.PreviewInspection()
    app = server.app
    rules={str(r) for r in app.url_map.iter_rules()}
    require({"/","/hands/jobs","/workflow/","/workflow/api/state","/workflow/api/update"} <= rules,
            "01 宿主尚未注册完整工作台接口")
    original = app.wsgi_app
    def readonly(environ, start_response):
        method=environ.get("REQUEST_METHOD")
        if method not in ("GET","HEAD","OPTIONS") and not (
                method=="POST" and environ.get("PATH_INFO")=="/workflow/api/update"):
            start_response("403 Forbidden",[("Content-Type","text/plain")])
            return [b"UI09 QA: disabled"]
        return original(environ,start_response)
    app.wsgi_app = readonly
    return app


@contextmanager
def temporary_server(app):
    from werkzeug.serving import make_server, WSGIRequestHandler
    class Quiet(WSGIRequestHandler):
        def log_request(self, code="-", size="-"):
            if isinstance(code,int) and code>=400:
                print("HTTP",code,self.path.split("?")[0],flush=True)
    server = make_server("127.0.0.1",0,app,threaded=True,request_handler=Quiet)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:"+str(server.server_port)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        require(not thread.is_alive(),"临时监听未正常结束")


def browser(out,node,origin=""):
    cmd=[str(node),str(CODE/"qa_browser.cjs"),str(out),origin]
    with (out/"browser.log").open("xb") as log:
        result=subprocess.run(cmd,executable=str(node),cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=300,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    report=out/"browser.json"
    require(report.exists(), "浏览器未生成记录，见 browser.log")
    data=json.loads(report.read_text(encoding="utf-8"))
    require(result.returncode==0 and "checks" in data,"浏览器运行失败，见 browser.log")
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formal",action="store_true",help="启动本次新建的临时桌面端口，执行产品验收")
    mode="formal" if parser.parse_args().formal else "prepare"
    out=new_run(mode)
    print(out,flush=True)
    results=dict(mode=mode,product="待测",checks=[],blocked=[],started=datetime.now().astimezone().isoformat(),
                 command=subprocess.list2cmdline([str(ROOT/"FlowHMR/runtime/python.exe"),"-B","-X","utf8",str(CODE/"qa.py")]
                                             +(["--formal"] if mode=="formal" else [])))
    code=1
    try:
        results["inputs"]=inputs()
        env=tools_env(out)
        os.environ.clear()
        os.environ.update(env)
        tempfile.tempdir=str(out/"Cache")
        node=Path(shutil.which("node"))
        audit_guard(out,results["blocked"],node)
        if mode=="prepare":
            require(not private(ROOT/"Results/UI01",out) and private(out/"Workflow",out),"写入边界异常")
            results["browser"]=browser(out,node)
            require(all(r["state"]=="ok" for r in results["browser"]["checks"]),"工具自检未完成")
            require(not any((out/"Workflow").iterdir()),"准备阶段不应产生工作台数据")
            results["tooling"]="已核工具，未启动桌面"
            code=0
        else:
            from qa_api import exercise, corrupt_copy, catalogue, record
            app=desktop(out)
            results["checks"].append(record("初始清单与证据",lambda:catalogue(app.test_client(),ROOT)))
            with temporary_server(app) as origin:
                results["origin"]=origin
                results["browser"]=browser(out,node,origin)
            results["checks"].extend(exercise(app,out))
            results["checks"].append(corrupt_copy(app,out))
            checks=results["checks"]+results["browser"]["checks"]
            failed=results["blocked"] or any(r["state"]=="fail" for r in checks)
            pending=any(r["state"]=="pending" for r in checks)
            code=1 if failed else 3 if pending else 0
            results["product"]={1:"发现异常",3:"部分待测",0:"自动检查完成，外观待审"}[code]
    except Exception:
        results["error"]=traceback.format_exc()
        print(results["error"],flush=True)
    finally:
        after=inputs()
        results["changedDuringTest"]=[k for k in sorted(set(results["inputs"])|set(after))
                                     if results["inputs"].get(k)!=after.get(k)]
        results["finished"]=datetime.now().astimezone().isoformat()
        results["exit"]=code
        save(out/"report.json",results)
    print(results.get("tooling",results["product"]),flush=True)
    return code


if __name__=="__main__":
    raise SystemExit(main())
