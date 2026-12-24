"""Local UE game capture and pose readback. Fresh output directories only."""
from take import RUN, ROOT, desktop, read, load, split, norm, dump, np
from live8 import perform
from stream import C, pack
from meshcheck import read as unpack
from surface import input0,xflips
from target import check_mesh
from metrics import turns, net
from assess import project
import subprocess as sp
import argparse
import json
from pathlib import Path

def readback(path):
    p,q,valid = unpack(path)
    z = np.empty((len(p),2,21,3))
    sides = np.array([33,0])
    z[:,:,0] = p[:,sides] @ C
    for k,idx in enumerate([4,0,1,2,3]):
        bones = sides[:,None]+np.arange(2+idx*3,5+idx*3)
        z[:,:,1+4*k:4+4*k] = p[:,bones] @ C
        z[:,:,4+4*k] = z[:,:,3+4*k]+np.einsum("nhij,hj->nhi",q[:,bones[:,-1]],
                                                      xflips[::-1]*input0["E"][idx,-1])@C
    z[~valid[:,::-1]]=np.nan
    ref = load(path/"RigTargets.npz")["cm"]
    assert np.nanmax(norm(z-ref))<.001
    return z

def record(folder,quick=False):
    out = desktop()
    video = out.parent/"constant.mp4"
    if quick:
        temp = folder/"Sample"
        temp.mkdir(exist_ok=False)
        lo,hi=608,674
        for name in ("delivery","Hands"):
            data = load(folder/(name+".npz"))
            obj = {k:(v[lo:hi] if v.ndim and len(v)==len(data["valid"]) else v) for k,v in data.items()}
            np.savez_compressed(temp/(name+".npz"),**obj)
            if name=="delivery":
                pack(obj,temp/"Performance.ahp",False,temp/"animation.npz")
        sp.run(["ffmpeg","-v","error","-i",str(video),"-ss",str(lo/30),"-frames:v",str(hi-lo),
                "-c:v","libx264","-threads","4","-preset","veryfast","-crf","15",str(temp/"rgb.mp4")],check=True)
        folder = temp
        video = temp/"rgb.mp4"
    assert not (folder/"UE").exists() and not (folder/"Performance-UE.mp4").exists()
    perform(video,folder,folder,folder/"UE",folder,"Performance")
    if not quick:
        verify(folder)

def verify(folder):
    a,b,m,f,d,aux,old,events,focal = read()
    oldxyz = readback(desktop())
    newxyz = readback(folder)
    data = {}
    for tag,p in [("ui07",oldxyz),("c01",newxyz)]:
        uv = project(p,d["K"])
        y = turns(p)
        thumb = y[:,:,0,:]
        n = net(uv)[:,:,0]
        vals = dict(maxIP=float(np.nanmax(thumb[...,1])),over90=int((thumb[...,1]>90).any(1).sum()),
                    angle642=thumb[642].tolist(),net642=n[642].tolist(),
                    jumps25=(np.sum((abs(np.diff(y,axis=0))>25).any(-1),axis=(0,1))).tolist())
        print(tag,vals,flush=True)
        data[tag]=vals
    audit = folder/"Readback"
    audit.mkdir(exist_ok=True)
    np.savez_compressed(audit/"bones.npz",before=oldxyz,after=newxyz)
    dump(audit/"angles.json",data)
    check_mesh(*unpack(folder),events,audit)

def metadata(folder):
    source = json.loads((desktop()/"summary.json").read_text(encoding="utf8"))
    info = {k:source[k] for k in ("frames","fps","width","height","camera")}
    scale = json.loads((folder/"scores.json").read_text())["ratio"]
    info.update(mode="C01 research",pair=dict(enabled=True,previewScale=scale,
        sync=source["pair"]["sync"],jointSource="phone-metric"))
    dump(folder/"summary.json",info)

def bake(folder):
    from post import bake as blender
    import os
    metadata(folder)
    blender(folder,folder,"Performance",True)
    exe = Path(os.environ["LOCALAPPDATA"])/"BlenderPortable/blender-4.5.17-windows-x64/blender.exe"
    sp.run([str(exe),"-b","--factory-startup","-t","4","--python-exit-code","1","-P",
            str(ROOT/"Project/Next/UI04/Code/verify_exports.py"),"--",str(folder)],check=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("mode",choices=["quick","full","check","bake"])
    args=parser.parse_args()
    folder=RUN/args.folder
    if args.mode=="check":
        verify(folder)
    elif args.mode=="bake":
        bake(folder)
    else:
        record(folder,args.mode=="quick")
