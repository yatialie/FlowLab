"""Exercise the production WebView2 startup invisibly with a synthetic, local-only picker."""
from pathlib import Path
import json
import sys
import time
import traceback

sys.path.insert(0,str(Path(__file__).parent))
import app
from test_launch import fixture, no_process, Process


def capture(window, path):
    from System import Action
    from System.Drawing import Point
    from System.IO import MemoryStream
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
    control=window.native.webview
    stream=MemoryStream()
    tasks=[]
    def paint():
        # A hidden WebView2 suspends its compositor. The test form is non-activating,
        # fully transparent and outside the desktop for this single offscreen paint.
        form=window.native
        form.ShowInTaskbar=False
        form.Opacity=0.0
        form.Location=Point(-30000,-30000)
        form.Show()
    def request():
        tasks.append(control.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream))
    control.Invoke(Action(paint))
    try:
        time.sleep(.7)
        control.Invoke(Action(request))
        assert tasks[0].Wait(5000)
        path.write_bytes(bytes(stream.ToArray()))
    finally:
        control.Invoke(Action(lambda:window.native.Hide()))
        stream.Dispose()


def main():
    base,job,files=fixture()
    outcome={"base":str(base),"passed":False}
    commands=[]
    def capture_command(cmd,log):
        commands.append(cmd)
        return Process()
    session=app.Session(base/"WebView",capture_command,lambda kind:job if kind=="job" else files[0],no_process)
    def inspect(window):
        try:
            js=window.evaluate_js
            def wait(condition):
                start=time.monotonic()
                while time.monotonic()-start<12:
                    if js(condition):
                        return
                    time.sleep(.1)
                raise AssertionError((condition,js("document.body.innerText")))
            wait("!document.getElementById('save').disabled")
            assert not window.native.Visible
            import webview.http
            assert webview.http.global_server is None
            js("document.getElementById('pickEmpty').click()")
            wait("!document.getElementById('frame').hidden")
            js("document.getElementById('import').click()")
            wait("document.getElementById('fov').value==='62'")
            outcome["form"]=js("""({
              width:innerWidth,height:innerHeight,video:document.getElementById('file').innerText,
              roi:Array.from(document.querySelectorAll('#roiRow input')).map(x=>+x.value),
              imageSize:[document.getElementById('frame').width,document.getElementById('frame').height],
              cameras:document.getElementById('cameras').innerText,title:document.title,
              choice:document.getElementById('edition').selectedOptions[0].textContent,
              warning:document.getElementById('notice').textContent
            })""")
            assert outcome["form"]["roi"]==[256,144,640,360]
            assert outcome["form"]["choice"]=="Vision2 · 试验"
            assert "需人工复核" in outcome["form"]["warning"]
            time.sleep(.4)
            capture(window,base/"native.png")
            js("document.getElementById('save').click()")
            wait("document.getElementById('status').dataset.state==='saved'")
            task,_=app.checks.inputs(session.last/"Input/job.json")
            assert task["target"]==app.checks.read(job)["target"] and len(task["views"])==2
            assert session.process is None and not window.native.Visible
            saved=session.last
            js("document.getElementById('run').click()")
            wait("document.getElementById('status').dataset.state==='running'")
            assert session.last!=saved and len(commands)==1
            cmd=commands[0]
            expected=app.ROOT/"Project/Next/Interaction01/Pipeline2/Code/pipeline.py"
            assert Path(cmd[4])==expected and cmd[-2:]==["--until","transfer"]
            assert app.checks.read(session.last/"launch.json")==dict(edition="Vision2",stage="transfer")
            assert not (session.last/"Result").exists()
            outcome["intercepted"]=cmd
            outcome["passed"]=True
        except Exception:
            outcome["error"]=traceback.format_exc()
        finally:
            window.destroy()
    try:
        app.start(session,hidden=True,ready=inspect)
    except Exception:
        outcome["error"]=traceback.format_exc()
    report=base/"native.json"
    report.write_text(json.dumps(outcome,ensure_ascii=False,indent=2),encoding="utf8")
    if sys.stdout:
        print(report.read_text(encoding="utf8"),flush=True)
    return 0 if outcome["passed"] else 1


if __name__=="__main__":
    sys.exit(main())
