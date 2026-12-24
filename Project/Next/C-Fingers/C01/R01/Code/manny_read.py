"""Blender-only local readout of the installed reference hand surface."""
from pathlib import Path
import numpy as np
import json, bpy, hashlib

R=Path(__file__).resolve().parents[6]
Q=R/"Hands/LensLab/QA"
key="Content/Characters/Mannequins/Meshes/SKM_Manny_Simple.uasset"
assert hashlib.sha256((R/"UE_UI02"/key).read_bytes()).digest()==hashlib.sha256((R/"Hands/LensLab/Stage"/key).read_bytes()).digest()
data=json.loads((Q/"neutral.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(Q/"Extrinsics.fbx"),use_anim=False,use_image_search=False,
                         ignore_leaf_bones=False,automatic_bone_orientation=False)
arm=next(o for o in bpy.data.objects if o.type=="ARMATURE")
obj=next(o for o in bpy.data.objects if o.type=="MESH" and "index_03_l" in o.vertex_groups)
print("mesh",obj.name,len(obj.data.vertices))
names=[n for n in data["bones"] if n in arm.data.bones and n.startswith(("hand","index","middle","pinky","thumb","ring"))]
pos=np.stack([np.array(arm.matrix_world@arm.data.bones[n].head_local)*100 for n in names])
target=np.array([data["transforms"][data["bones"].index(n)][:3] for n in names])
u,s,v=np.linalg.svd((pos-pos.mean(0)).T@(target-target.mean(0)))
rot=u@v
offset=target.mean(0)-pos.mean(0)@rot
error=np.linalg.norm(pos@rot+offset-target,axis=-1).max()
print("rest error cm",error,"hand bones",len(names))
assert error<.01 and len(names)>=32
pads={}
for side in ["l","r"]:
    for digit in ["thumb","index","middle","ring","pinky"]:
        name=f"{digit}_03_{side}"
        idx=obj.vertex_groups[name].index
        pts=[np.array(obj.matrix_world@pt.co)*100 for pt in obj.data.vertices
              if any(w.group==idx and w.weight>.95 for w in pt.groups)]
        assert len(pts)>20
        pads[name]=np.unique(np.array(pts)@rot+offset,axis=0)
        print(name,len(pads[name]))
with (Path(__file__).resolve().parents[1]/"Runs/Distal.local.npz").open("xb") as f:
    np.savez_compressed(f,**pads)
