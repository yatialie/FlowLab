"""Synthetic launcher checks. The runner and result opener are always replaced."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import unittest

sys.path.insert(0,str(Path(__file__).parent))
import app


def fixture():
    test=app.WORK/"Test"
    test.mkdir(exist_ok=True,parents=True)
    base=Path(tempfile.mkdtemp(prefix="Form-",dir=test))
    files=[]
    for i,pattern in enumerate(("testsrc2","smptebars")):
        f=base/f"素材 {i+1}.mp4"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-f","lavfi","-i",
                        f"{pattern}=size=1280x720:rate=25","-frames:v","16","-threads","1","-an",
                        "-c:v","libx264","-pix_fmt","yuv420p",str(f)],check=True,creationflags=app.NO_WINDOW)
        files.append(f)
    job=dict(version=1,views=[dict(video=f.name,roi=[256,144,640,360],hfov=62,pose=[i*25,0,0,0,0,0,1])
                            for i,f in enumerate(files)],
             source=dict(shape="box",size_cm=[14,8,30]),target=dict(shape="cylinder",size_cm=[12,12,19],color=[50,88,144]))
    path=base/"job.json"
    path.write_text(json.dumps(job,ensure_ascii=False),encoding="utf8")
    return base,path,files


def no_process(*args):
    raise AssertionError("禁止调用实际流水线")


class Process:
    code=None

    def poll(self):
        return self.code


def form(imported):
    return dict(source=imported["source"],target=imported["target"],
                views=[{k:item[k] for k in ("token","roi","hfov","pose")} for item in imported["views"]])


class LaunchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base,cls.job,cls.inputs=fixture()
        print(cls.base,flush=True)
        session=app.Session(cls.base/"Browser",no_process,lambda _:cls.job, no_process)
        sample=session.choose("job")
        (cls.base/"testdata.json").write_text(json.dumps(sample),encoding="utf8")
        (cls.base/"test.html").write_text(app.form_html(),encoding="utf8")

    def setUp(self):
        self.args=[]
        self.opened=[]
        self.session=app.Session(self.base/"Jobs",self.fake,lambda k:self.job if k=="job" else self.inputs[0],
                                 self.opened.append)
        self.images=[self.job,*self.inputs]
        self.before=[app.checks.sha(p) for p in self.images]

    def fake(self,cmd,log):
        self.args.append(cmd)
        log.write_text("SYNTHETIC",encoding="utf8")
        return Process()

    def tearDown(self):
        self.assertEqual([app.checks.sha(p) for p in self.images],self.before)

    def test_create_preserve_inputs_and_collision(self):
        params=form(self.session.choose("job"))
        with patch.object(app.secrets,"token_hex",return_value="collision"), patch.object(app,"datetime") as clock:
            clock.now.return_value.strftime.return_value="isolated-"
            self.session.create(params,"save")
            f=self.session.last/"Input/job.json"
            frozen=app.checks.sha(f)
            with self.assertRaises(FileExistsError):
                self.session.create(params,"save")
            self.assertEqual(app.checks.sha(f),frozen)
        task,records=app.checks.inputs(f)
        self.assertEqual(task["target"],params["target"])
        self.assertEqual([s["sha256"] for s in records],self.before[1:])
        self.assertFalse(self.args)

    def test_single_camera(self):
        item=self.session.choose("video")
        self.assertEqual((item["width"],item["height"]),(1280,720))
        params=dict(source=dict(shape="cylinder",size_cm=[7,7,12]),
                    target=dict(shape="box",size_cm=[8,9,10],color=[1,2,3]),
                    views=[dict(token=item["token"],roi=[40,50,80,90])])
        self.session.create(params,"transfer")
        view=app.checks.read(self.session.last/"Input/job.json")["views"][0]
        self.assertEqual(set(view),{"video","roi"})
        self.assertEqual(self.args[0][-2:],["--until","transfer"])
        self.assertTrue(self.session.status()["running"])
        with self.assertRaises(ValueError):
            self.session.create(params,"ue")
        self.assertEqual(len(self.args),1)

    def test_stage_and_result(self):
        params=form(self.session.choose("job"))
        self.session.create(params,"ue","Vision")
        cmd,=self.args
        self.assertEqual(cmd[:5],[str(app.ROOT/"FlowHMR/runtime/python.exe"),"-B","-X","utf8",str(app.PIPE/"pipeline.py")])
        self.assertEqual(cmd[5:],["--job",str(self.session.last/"Input/job.json"),"--out",str(self.session.last/"Result"),"--until","ue"])
        result=self.session.last/"Result"
        self.assertFalse(result.exists())
        result.mkdir()
        (result/"Review.html").write_text("SYNTHETIC")
        with self.assertRaises(ValueError):
            self.session.open("review")
        (result/"pipeline.json").write_text(json.dumps(dict(status="partial",reasons=["test"])))
        self.session.process.code=0
        self.assertEqual(self.session.status()["status"],"partial")
        self.session.open("review")
        self.assertEqual(self.opened,[str(result/"Review.html")])

    def test_reject(self):
        bad=dict(token="not selected",roi=[10,10,80,80])
        params=form(self.session.choose("job"))
        for invalid in (bad,dict(params["views"][0],roi=[1055,512,400,400]),
                        dict(params["views"][0],pose=[0]*7),dict(params["views"][0],hfov=None)):
            with self.assertRaises(ValueError):
                self.session.create(dict(params,views=[invalid,params["views"][1]]),"transfer")
        with self.assertRaises(ValueError):
            self.session.create(params,"anything")
        obj=app.checks.read(self.job)
        obj["views"][0]["video"]="../unknown.mp4"
        f=self.base/"escape.json"
        f.write_text(json.dumps(obj))
        with self.assertRaises(ValueError):
            app.import_task(f)
        self.assertFalse(self.args)

    def test_changed_media(self):
        item=self.session.choose("video")
        _,meta=self.session.selected[item["token"]]
        meta["sha256"]="stale"
        params=dict(source={},target={},views=[dict(token=item["token"],roi=[40,50,80,90])])
        with self.assertRaisesRegex(ValueError,"变化"):
            self.session.create(params,"save")
        self.assertFalse(self.args)

    def test_optional_tools(self):
        with patch.object(app,"DELIVERY",self.base):
            for key,(names,message) in app.PAGES.items():
                self.assertEqual(app.Bridge(self.session).invoke("open",key), {"ok":False,"message":message})
                page=self.base/names[0]
                with page.open("x",encoding="utf8") as f:
                    f.write("synthetic")
                self.session.open(key)
                self.assertEqual(self.opened[-1],str(page))

    def test_experimental_default(self):
        params=form(self.session.choose("job"))
        report=app.Bridge(self.session).invoke("create",dict(form=params,stage="transfer"))
        self.assertEqual(report["value"]["edition"],"Vision2")
        self.assertEqual(self.args[0][4],str(app.EDITIONS["Vision2"]/"pipeline.py"))
        with self.assertRaises(ValueError):
            app.argument_list(self.job,self.base/"Result","transfer","../unknown")
        self.assertNotIn("edition",app.checks.read(self.session.last/"Input/job.json"))

    def test_restore_original(self):
        self.session.create(form(self.session.choose("job")),"ue","Vision")
        prior=self.session.last
        old=app.checks.sha(prior/"Input/job.json")
        reopened=app.Session(self.session.root,self.fake,lambda _:prior/"Input/job.json",no_process)
        settings=reopened.choose("job")
        self.assertEqual((settings["edition"],settings["stage"]),("Vision","ue"))
        reopened.create(form(settings),settings["stage"],settings["edition"])
        self.assertEqual(self.args[-1][4],str(app.PIPE/"pipeline.py"))
        self.assertNotEqual(prior,reopened.last)
        self.assertEqual(old,app.checks.sha(prior/"Input/job.json"))


if __name__=="__main__":
    unittest.main(verbosity=2)
