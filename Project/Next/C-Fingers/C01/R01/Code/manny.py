"""Send the accepted metric landmarks into an isolated FlowBridge take under a fresh name."""
import os
import subprocess
import sys
import uuid
from pathlib import Path

root = Path(__file__).resolve().parents[6]
sys.path.insert(0,str(root/"Tools/Desktop/UI02"))
import pipeline as bridge
from stream import pack,read,save,ROOT,digest
import numpy as np

def run(src,adapt=False,surface=False):
    info = read(src/"summary.json")
    assert info["pair"]["enabled"] and info["mode"]=="C01 research"
    adapt = adapt or surface
    targetfile=src/("MannySurface.npz" if surface else "MannyTargets.npz")
    out = src/("MannySurface" if surface else "MannyFit" if adapt else "Manny")
    out.mkdir(exist_ok=False)
    uid = uuid.uuid4().hex
    spec = pack(out,src,"hands",uid)
    assert spec["jointSource"]=="phone-metric"
    assert not (ROOT/"Content"/spec["base"].removeprefix("/Game/")).exists()
    valid=np.load(src/"Hands.npz")["valid"]
    assert spec["tracked"] == valid.sum(0).tolist()
    z=np.fromfile(out/"input.flm",offset=20,dtype="<f4").reshape(-1,2,68)
    x=np.load(src/"Capture.npz")["camera_m"]*100
    x[...,2]+=spec["eyeDeltaCm"]
    assert np.allclose(z[:,:,1:64].reshape(x.shape)[valid],x[valid],atol=.00001)
    if adapt:
        targets=np.load(targetfile)
        assert np.array_equal(valid,targets["valid"])
        target=targets["cm"]
        target[...,2]+=spec["eyeDeltaCm"]
        assert np.array_equal(target[:,:,0][valid],x[:,:,0][valid]) and np.isfinite(target[valid]).all()
        z[:,:,1:64][valid] = target[valid].reshape(-1,63)
        with (out/"input.flm").open("r+b") as stream:
            stream.seek(20)
            z.tofile(stream)
        spec.update(stream=digest(out/"input.flm"),jointSource="Manny-target",targetHash=digest(targetfile))
        save(out/"take.json",spec)
    meta=bridge.bake(out,spec)
    stats=bridge.record(out,spec,meta)
    print("Replay",stats,flush=True)
    clip=root/"Results/UI01"/(root/"Project/Next/UI07/Runs/desktop.txt").read_text().strip()/"Run/constant.mp4"
    film=bridge.compare(out,spec,clip,0,src)
    exe=Path(os.environ["LOCALAPPDATA"])/"BlenderPortable/blender-4.5.17-windows-x64/blender.exe"
    subprocess.run([str(exe),"-b","--factory-startup","-t","4","--python-exit-code","1","-P",
          str(root/"Tools/Desktop/UI02/verify_fbx.py"),"--",str(out/meta["fbx"])],check=True)
    save(out/"checked.json",dict(film=film,stats=stats,asset=meta,fbx=read(out/"fbx-readback.json")))
    print("Manny verified",spec["base"],flush=True)

if __name__=="__main__":
    run(Path(__file__).resolve().parents[1]/"Runs"/sys.argv[1],"--adapt" in sys.argv,"--surface" in sys.argv)
