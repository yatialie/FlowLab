"""Only synthetic CFR frames, fake worker signatures and stage doubles. Never run a model or UE."""
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).parent))
import pipeline as p
from checks import read, sha

FPS, N, W, H = 24, 36, 320, 180


def movie(path, pattern="testsrc2", count=N):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-f","lavfi","-i",
                    f"{pattern}=size={W}x{H}:rate={FPS}","-frames:v",str(count),"-an",
                    "-c:v","libx264","-threads","1","-g","8","-pix_fmt","yuv420p",str(path)],check=True)


def ahp(file, n=N):
    with file.open("xb") as f:
        f.write(struct.pack("<4siiiffff",b"AHP1",1,n,66,FPS,62,W/H,0))
        for i in range(66):
            name={0:"wrist_R",33:"wrist_L"}.get(i,f"test{i}")
            f.write(struct.pack("<32s",name.encode("ascii")))
        a=np.zeros((n,1+66*7),"<f4")
        a[:,7::7]=1
        f.write(a.tobytes())


def stub_hands(path, video, fov=None):
    run=path/"UserRuns/Near-synthetic"
    export=run/"Export"
    export.mkdir(parents=True)
    shutil.copyfile(video,path/"input.mp4")
    key=sha(video)
    cfg=dict(mode="hands",ext=".mp4",quality="full",preset="near",movie=False,fov=fov)
    p.write(path/"run.json",dict(synthetic=True,exit=0,source_sha256=key,input_sha256=key,fresh=True,
                                 frames_from_start=None,config=cfg,**{k:sha(v) for k,v in p.STAMP.items()}))
    p.write(run/"input.json",dict(hash=key,quality="full",build="8.2 synthetic",normalized=False,
                                  width=W,height=H,frames=N,fps=FPS))
    sig=dict(sha256=key,quality="full",cameraOverride=fov)
    p.write(run/"input-rgb.json",sig)
    p.write(export/"measured.json",dict(**sig,fps=FPS))
    ahp(export/"Performance.ahp")
    valid=np.ones((N,2),bool)
    valid[:3,0]=False
    obs=valid.copy()
    obs[4:8,1]=False
    np.savez(export/"Hands.npz",valid=valid,obs=obs,fps=FPS,size=[W,H],focal=250,
             uv=np.zeros((N,2,21,2)),xyz=np.zeros((N,2,21,3)),touch=valid,cuts=np.zeros(N,bool))
    np.savez(export/"RigTargets.npz",synthetic=True)
    p.write(path/"check.json",dict(synthetic=True,frames=N,fps=FPS,input_sha256=key,source_sha256=key,
         algorithm={k:sha(v) for k,v in p.STAMP.items()},
         artifacts={f.name:sha(f) for f in export.iterdir()}))


class Isolated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=p.ROOT/"Results/Interaction01/Pipeline2/Test"
        root.mkdir(parents=True,exist_ok=True)
        cls.base=Path(tempfile.mkdtemp(prefix="Synthetic-",dir=root))
        print(cls.base,flush=True)
        code=cls.base/"doubles"
        code.mkdir()
        def stub(name):
            f=code/(name+".py")
            f.write_text("# Synthetic test only: "+name,encoding="utf8")
            return f
        # Fixtures cannot pass as a real 8.2 run outside this test process.
        for table in (p.ENTRY,p.STAMP):
            ctx=patch.dict(table,{k:stub(k) for k in table})
            ctx.start()
            cls.addClassCleanup(ctx.stop)
        cls.engine=dict(dll_sha256="fake-build")
        cls.rig=stub("rig")
        def versions(step,entry):
            if step=="transfer":
                return {"8.2:rig":sha(cls.rig)}
            if step in ("ue","play"):
                return {"ue:receipt":p.signature(cls.engine),"ue:dll":cls.engine["dll_sha256"]}
            return {}
        replacements=patch.object(p.dependencies,"external",versions)
        replacements.start()
        cls.addClassCleanup(replacements.stop)
        cls.job=cls.base/"job.json"
        cls.reuse=cls.base/"signed"
        cls.video=cls.base/"镜头 一.mp4"
        cls.other=cls.base/"view-2.mp4"
        movie(cls.video)
        movie(cls.other,"smptebars")
        cls.view=dict(video=cls.video.name,roi=[20,25,60,65])
        cls.static=dict(shape="box",size_cm=[8,13,19])
        cls.task=dict(version=1,views=[cls.view],source=cls.static)
        p.write(cls.job,cls.task)
        stub_hands(cls.reuse/"0",cls.video)
        stub_hands(cls.reuse/"1",cls.other,62)

    def setUp(self):
        self.calls=[]
        self.mode="normal"

    def simulate(self,cmd,log):
        self.calls.append(cmd)
        log.write_text("synthetic test",encoding="utf8")
        if p.ENTRY["hands"] in cmd:
            self.assertEqual(cmd[cmd.index("--quality")+1],"full")
            self.assertNotIn("--frames",cmd)
            self.assertNotIn("--side",cmd)
            fov=float(cmd[cmd.index("--fov")+1]) if "--fov" in cmd else None
            stub_hands(cmd[6],cmd[5],fov)
            return 0
        input_pose=[0,0,0,0,0,0,1]
        if p.ENTRY["ue"] in cmd:
            out=cmd[cmd.index("-Out")+1]
            out.mkdir()
            play="-Play" in cmd
            if play:
                movie(out/"UE.mp4","testsrc2",N+5)
            else:
                shutil.copyfile(self.other,out/"UE.mp4")
            n=N+5 if play else N
            if self.mode=="sync":
                n-=1
            (out/"runtime.csv").write_text("frame,clock_s,source_frame,source_s,owner,visible,L,R\n"+"".join(
                f"{i},{i/FPS},{i%N},{(i%N)/FPS},-,{int(i%N!=2)},0,1\n" for i in range(n)))
            with (out/"UE-pose.bin").open("wb") as f:
                for i in range(n):
                    f.write(struct.pack("<i",i)+struct.pack("<7f",*input_pose)*66)
            for name in ("bones.txt","frames.csv","Render.log"):
                (out/name).write_text("synthetic")
            mode="controller" if play else "replay"
            inputs={k:sha(out.parent/"transfer"/k) for k in ("Performance.ahp","clip.json")}
            p.write(out/"input.json",dict(mode=mode,sha256=inputs,frames=N,fps=FPS,
                                         engine=self.engine,scripts=p.code_version("ue")))
            p.write(out/"exit.json",dict(exit_code=0))
            p.write(out/"verified.json",dict(mode=mode,inputs=inputs,source_frames=N,frames=n,fps=FPS,
                                             dll_sha256="other" if self.mode=="olddll" else self.engine["dll_sha256"],
                                             sha256={f.name:sha(f) for f in out.iterdir()}))
            return 0
        out=cmd[-1]
        out.mkdir()
        common=dict(version=1,frames=N,fps=FPS,status="partial",reasons=["合成测试 · 诊断"])
        export=next((out.parent/"hands/0/UserRuns").glob("Near-*/Export"))
        source=dict(hands=sha(export/"Hands.npz"),ahp=sha(export/"Performance.ahp"))
        if p.ENTRY["vision"] in cmd:
            if self.mode=="interrupt":
                raise KeyboardInterrupt
            if self.mode=="reject":
                p.write(out/"solve.json",dict(version=1,status="rejected",reasons=["证据不足 <script>"]))
                return 0
            samples=[]
            for i in range(N):
                left=dict(points=None,hand="missing",phase=-1)
                right=dict(points=[[j,1,2] for j in range(21)],hand="estimated" if 4<=i<8 else "observed",phase=int(i>N//2))
                samples.append(dict(pose=None if i==2 else input_pose,prop="missing" if i==2 else "estimated",
                                    L=left,R=right))
            p.write(out/"solve.json",dict(**common,samples=samples,space="world" if self.mode=="space" else "estimated"))
            if self.mode!="nodigest":
                proof=dict(**source,video=sha(self.video),engine=sha(p.STAMP["engine"]),worker=sha(p.STAMP["worker"]))
                p.write(out/"evidence.json",dict(job_sha256=sha(self.job),views=[proof]))
        else:
            if self.mode=="decline":
                p.write(out/"rejected.json",dict(version=1,status="rejected",reasons=["不支持的轨迹"]))
                return 3
            ahp(out/"Performance.ahp")
            prop=dict(**self.static,color=[50,51,52],visible=[i!=2 for i in range(N)],pose=[input_pose]*N,owner=[None]*N)
            if self.mode=="hidden":
                prop["owner"][2]="R"
            p.write(out/"clip.json",dict(**common,object=prop,hands=dict(L=[False]*N,R=[True]*N),
                                      rig=dict(ahp="Performance.ahp",space="world"),controls=dict(wait_frames=[])))
            p.write(out/"evidence.json",dict(synthetic=True))
            if self.mode=="contradiction":
                p.write(out/"rejected.json",dict(version=1,status="rejected",reasons=["互斥"]))
            if self.mode!="nomanifest":
                p.write(out/"manifest.json",dict(status="partial",job=sha(self.job),
                    vision=sha(out.parent/"vision/solve.json"),hands=[dict(view=0,**source)],
                    inputs=dict(code=p.code_version("transfer")),
                    outputs={name:sha(out/name) for name in ("Performance.ahp","clip.json","evidence.json")}))
        return 0

    def batch(self,folder,until="ue",reuse=True,job=None,play=False,code=0):
        args=["--job",str(job or self.job),"--out",str(self.base/folder),"--until",until]
        if reuse:
            args+=["--reuse-hands",str(self.reuse if reuse is True else reuse)]
        if play:
            args+=["--play"]
        result=p.Batch(p.arguments(args),self.simulate).start()
        report=read(self.base/folder/"pipeline.json")
        self.assertEqual(code,result,report["reasons"])
        return report

    def test_full(self):
        r=self.batch("paired",play=True)
        self.assertEqual(r["status"],"partial")
        self.assertEqual(len(self.calls),4)
        r=self.batch("paired",play=True)
        self.assertEqual(len(self.calls),4)
        self.assertEqual(r["stages"]["vision"]["operation"],"cached")
        self.assertEqual(r["stages"]["hands/0"]["operation"],"cached")

    def test_resume(self):
        self.mode="interrupt"
        self.batch("resume",code=130)
        self.mode="normal"
        r=self.batch("resume","transfer")
        self.assertEqual(r["stages"]["hands/0"]["operation"],"cached")
        self.assertTrue(any((self.base/"resume/_history").iterdir()))
        self.assertEqual(len(self.calls),3)

    def test_rejected_and_missing(self):
        for mode in ("reject","decline","space","hidden","sync"):
            self.mode=mode
            report=self.batch(mode,code=3 if mode in ("reject","decline") else 1)
            self.assertIn(report["status"],("rejected","failed"))
            self.assertNotIn("play",report["stages"])

    def test_wrong_reuse(self):
        self.batch("wrong",reuse=self.reuse/"1",code=1)
        broken=self.base/"broken"
        shutil.copytree(self.reuse/"0",broken)
        ahp_file=next(broken.glob("UserRuns/*/Export/*.ahp"))
        body=bytearray(ahp_file.read_bytes())
        body[-7*4]=1
        ahp_file.write_bytes(body)
        self.batch("changed",reuse=broken,code=1)
        self.assertFalse(self.calls)

    def test_hands(self):
        self.batch("raw","hands",reuse=self.reuse/"0")
        self.assertFalse(self.calls)
        self.batch("raw","hands")
        self.assertFalse(self.calls)
        h=self.base/"raw"/"hands"/"0"/"run.json"
        h.write_bytes(h.read_bytes()+b" ")
        r=self.batch("raw","hands",code=1)
        self.assertIn("摘要",str(r["reasons"]))

    def test_two_cameras(self):
        second=dict(video=self.other.name,roi=[3,5,62,36],hfov=62,pose=[30,0,0,0,0,0,1])
        job=self.base/"two.json"
        p.write(job,dict(self.task,views=[self.view,second]))
        self.batch("both","hands",job=job,reuse=False)
        self.assertNotIn("--fov",self.calls[0])
        self.assertIn("--fov",self.calls[1])
        self.batch("reuseboth","hands",job=job)
        self.assertEqual(len(self.calls),2)

    def test_input_guard(self):
        for k,extra in enumerate([dict(action="invalid"),dict(views=[dict(self.view,video="../input.mp4")]),
                                  dict(views=[dict(self.view,hfov=None)])]):
            file=self.base/f"invalid{k}.json"
            p.write(file,dict(self.task,**extra))
            self.batch(f"blocked{k}",job=file,code=1)
        self.assertFalse(self.calls)

    def test_evidence_and_cache(self):
        for mode in ("nodigest","nomanifest","contradiction","olddll"):
            self.mode=mode
            self.assertEqual(self.batch(mode,code=1)["status"],"failed")
        self.mode="normal"
        self.batch("revision")
        self.calls=[]
        self.rig.write_text("updated dependency")
        self.batch("revision")
        self.assertEqual(len(self.calls),2)
        self.assertIn(p.ENTRY["transfer"],self.calls[0])
        self.calls=[]
        self.engine["dll_sha256"]="new-build"
        self.batch("revision")
        self.assertEqual(len(self.calls),1)
        self.assertIn(p.ENTRY["ue"],self.calls[0])

    def test_hand_prop_boundary(self):
        visible=dict(points=[[i,1.,2.] for i in range(21)],hand="observed",phase=0)
        absent=dict(points=None,hand="missing",phase=-1)
        pose=[0,0,0,0,0,0,1]
        def sample(h,prop):
            return dict(L=h,R=absent,pose=pose if prop else None,prop="observed" if prop else "missing")
        def result(samples):
            frames=dict(frames=len(samples),fps=30)
            doc=dict(version=1,**frames,status="ok",reasons=[],space="world",samples=samples)
            return p.checks.vision(doc,frames,False)[0]
        self.assertEqual(result([sample(visible,True)]*4),"ok")
        self.assertEqual(result([sample(dict(visible,points=[[0,0,0]]*21),True)]*4),"partial")
        for row in (sample(absent,False),sample(absent,True),sample(visible,False),
                    sample(dict(visible,phase=2,points=None),False),
                    sample(dict(visible,phase=3),False),
                    sample(dict(visible,points=[None]*21),True)):
            self.assertEqual(result([row]*4),"rejected")
        self.assertEqual(result([sample(absent,True),sample(visible,False)]),"rejected")

    def test_build_boundary(self):
        base=self.base/"fake-build"
        engine=base/"engine"
        stage=base/"stage"
        (engine/"Build").mkdir(parents=True)
        stage.mkdir()
        p.write(engine/"Build/Build.version",dict(major=1))
        file=base/"code.cpp"
        file.write_text("code")
        shutil.copyfile(file,stage/file.name)
        dll=stage/"module.dll"
        dll.write_text("build")
        receipt=base/"proof.json"
        p.write(receipt,dict(staged={file.name:sha(file)},engine=dict(major=1),dll_sha256=sha(dll)))
        def inspect():
            return p.dependencies.build_inputs({file.name:file},stage,receipt,dll,engine)
        inspect()
        for changed in (file,stage/file.name,dll):
            old=changed.read_bytes()
            changed.write_bytes(b"stale")
            with self.assertRaises(ValueError):
                inspect()
            changed.write_bytes(old)
        entry=base/"solve.py"
        entry.write_text("import helper")
        helper=base/"helper.py"
        helper.write_text("x=1")
        first=p.dependencies.modules(entry)
        (base/"test_vision.py").write_text("test=True")
        self.assertEqual(first,p.dependencies.modules(entry))
        helper.write_text("x=2")
        self.assertNotEqual(first,p.dependencies.modules(entry))
        rig=base/"Assets"
        rig.mkdir()
        binding=rig/"bones.json"
        binding.write_text("[]")
        p.write(receipt,dict(source=[],dependencies=["Assets/bones.json"],
                             files={"Hands/AutoHands8/Assets/bones.json":sha(binding)}))
        first=p.dependencies.hands(base,receipt,dll)
        dll.write_text("other-weights")
        self.assertNotEqual(first,p.dependencies.hands(base,receipt,dll))
        binding.write_text("changed")
        with self.assertRaises(ValueError):
            p.dependencies.hands(base,receipt,dll)


if __name__=="__main__":
    unittest.main(verbosity=2)
