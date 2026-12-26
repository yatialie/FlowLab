"""Export S3 world-space editable actions using only the generated streams."""
import argparse
import csv
import json
import os
import subprocess
from cycle3 import VARIANTS, Path, unpack, digest, put, np, ahp
from editable import convert, wxyz
from model import PLANE, R


def build(clips, target, raw, blender):
    target.mkdir(exist_ok=False,parents=True)
    info=json.loads((clips/"manifest.json").read_text("utf8"))
    with (clips/"Motion.csv").open(encoding="utf8") as f:
        rows=list(csv.DictReader(f))
    n=len(rows)
    if info.get("status")!="generated" or [int(r["frame"]) for r in rows]!=list(range(n)):
        raise ValueError("No complete S3 track")
    q=R.from_quat(np.asarray([[r["q"+k] for k in "xyzw"] for r in rows],float)).as_matrix()
    motion=np.asarray([[r["d"+k] for k in "xyz"] for r in rows],float)
    phases=np.array([int(r["phase"]) for r in rows])
    outputs={}
    for tag, (scale,origin) in VARIANTS.items():
        path=clips/(tag+".ahp")
        if digest(path)!=info["variants"][tag]["sha256"]:
            raise ValueError("Mismatched hand stream")
        p,rot,fps,rest=unpack(path)
        if len(p)!=n or abs(fps-info["fps"])>.001 or rest>.01:
            raise ValueError("Mismatched clock")
        pos=((q[:,None]@p[...,None])[...,0]+motion[:,None,:]+origin)@PLANE
        world=PLANE@q[:,None]@rot
        local=world.copy()
        loc=np.zeros_like(pos)
        for j,parent in enumerate(ahp.par):
            if parent<0:
                loc[:,j]=pos[:,j]-ahp.rest[j]
            else:
                local[:,j]=world[:,parent].transpose(0,2,1)@world[:,j]
        prop_q=PLANE@q@PLANE
        meta=dict(clip=tag,ahp=digest(path),motion=digest(clips/"Motion.csv"),
                  evidence=digest(clips/"evidence.csv"),fps=fps,origin=origin,scale=scale)
        np.savez_compressed(target/(tag+".npz"),pos=pos,rot=world,fps=fps,loc=loc,curves=wxyz(local),
                            prop=(motion+origin)@PLANE,prop_rot=prop_q,prop_q=wxyz(prop_q),
                            phase=phases,scale=scale,fov=46.,names=ahp.names,lineage=json.dumps(meta))
        outputs[tag]=meta
    for index,folder in enumerate(raw):
        name="Original"+chr(65+index)
        path,=folder.glob("UserRuns/Near-*/Export/Performance.ahp")
        if digest(path)!=info["source"]["viewHashes"][index]:
            raise ValueError("Unadjusted source differs")
        outputs[name]=convert(path,target/(name+".npz"))
    task=[str(blender),"--background","--factory-startup","--disable-autoexec","-t","2",
          "--python-exit-code","1","--python",str(Path(__file__).with_name("bake_blender.py")),
          "--",str(target.resolve()),*outputs]
    with (target/"verify.log").open("xb") as log:
        subprocess.run(task,stdout=log,stderr=subprocess.STDOUT,check=True)
    for name,meta in outputs.items():
        meta.update(blend=digest(target/(name+".blend")),checks=json.loads((target/(name+".json")).read_text()))
    put(target/"manifest.json",outputs)
    print("Blender verified",n,"samples each",list(outputs))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clips",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--raw",nargs=2,type=Path,default=[])
    parser.add_argument("--blender",default=Path(os.environ["LOCALAPPDATA"])/
                        "BlenderPortable/blender-4.5.17-windows-x64/blender.exe",type=Path)
    build(**vars(parser.parse_args()))
