"""Convert the already-baked world performance to editable Blender tracks."""
import argparse
import os
from pathlib import Path
import subprocess
from fit import k, np, Rot, read, save, sha
from audit import decode


def curves(rot):
    a=Rot.from_matrix(rot.reshape(-1,3,3)).as_quat().reshape(*rot.shape[:-2],4)
    a[1:]*=np.cumprod(np.where((a[1:]*a[:-1]).sum(-1,keepdims=True)<0.,-1.,1.),axis=0)
    return a[..., [3,0,1,2]]


def convert(path,out,blender):
    path=path.resolve()
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    clip=read(path)
    source=path.with_name(clip["rig"]["ahp"])
    p,q,fps,error=decode(source)
    if error>.001 or len(p)!=clip["frames"] or abs(fps-clip["fps"])>.002:
        raise ValueError("Incorrect clock or bind pose")
    # The canonical mesh of the L hand is reflected at bind, while Blender
    # object and bone rotations must remain proper rotations.
    q[:,33:]=q[:,33:] @ np.diag(k.xflips[1])
    y=k.stream.Y
    p=p @ y
    q=y @ q
    local=q.copy()
    for i,j in enumerate(k.stream.par):
        if j>=0:
            local[:,i]=q[:,j].swapaxes(1,2) @ q[:,i]
    pose=np.asarray(clip["object"]["pose"])
    prop_pos=pose[:,:3] @ y
    prop_rot=y @ Rot.from_quat(pose[:,3:]).as_matrix() @ y
    np.savez_compressed(out/"channels.npz",positions=p,rotations=q,local=curves(local),
                        object_position=prop_pos,object_rotation=prop_rot,object_quat=curves(prop_rot),
                        names=k.stream.names,rest=k.stream.rest)
    cmd=[str(blender),"--background","--factory-startup","--disable-autoexec","-t","2",
         "--python-exit-code","2","--python",str(Path(__file__).with_name("export_blend.py")),
         "--",str(path),str(out)]
    with (out/"build.log").open("xb") as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,
                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    manifest=dict(clip=sha(path),ahp=sha(source),blend=sha(out/"Interaction.blend"),
                  verified=read(out/"readback.json"))
    save(out/"manifest.json",manifest)
    return manifest


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--blender",type=Path,default=Path(os.environ["LOCALAPPDATA"])/
                        "BlenderPortable/blender-4.5.17-windows-x64/blender.exe")
    args=parser.parse_args()
    print(convert(args.clip,args.out,args.blender))
