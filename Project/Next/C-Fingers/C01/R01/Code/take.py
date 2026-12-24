"""Paths for the local regression. The shape and pose modules never read assessment labels."""
import os
from pathlib import Path
import sys
import json
import numpy as np

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[4]
RUN = HERE / "Runs"
SIX = ROOT / "Project/Next/UI06/Runs"
SEVEN = ROOT / "Project/Next/UI07/Runs"
REVIEW = ROOT / "Deliveries/FlowLab-C01"
sys.path[:0] = [str(p) for p in (ROOT/"Tools/Desktop", ROOT/"Hands/AutoHands8/Tools",
                                  SIX.parent/"Code", SEVEN.parent/"Code")]
from UI04.palm import norm, unit
from joints import basis

def load(file):
    with np.load(file, allow_pickle=False) as archive:
        return dict(archive)

def desktop():
    key = (SEVEN/"desktop.txt").read_text().strip()
    return ROOT / "Results/UI01" / key / "Run/Export"

def read():
    a, b, m, f, d, aux = (load(SIX / (k+".npz")) for k in
                           ("A/obs","B/obs","mapping","fusion","A/data","B/data"))
    old = load(SEVEN/"trial.npz")
    out = desktop()
    cap = load(out/"Capture.npz")
    good = f["valid"]
    assert np.array_equal(good,cap["valid"]) and np.array_equal(f["secondary"],cap["wrist_inferred"])
    assert np.array_equal(cap["playback_index"],np.arange(len(good)))
    assert np.allclose(old["camera"][good],cap["camera_m"][good]*100,atol=1e-5)
    assert np.allclose(old["rig"][good],load(out/"RigTargets.npz")["cm"][good],atol=1e-5)
    assert np.array_equal(cap["K"],d["K"])
    assert np.allclose(np.linalg.det(basis(a["x"]))[good],np.broadcast_to([-1,1],good.shape)[good],atol=.001)
    ev = json.loads((out/"Fingertips.json").read_text(encoding="utf8"))["events"]
    focal = json.loads((SIX/"analysis.json").read_text())["geo"]["focal"]
    return a,b,m,f,d,aux,old,ev,focal

def split(x):
    return x[:,:,1:].reshape(len(x),2,5,4,x.shape[-1])

def dump(file,obj):
    file.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
