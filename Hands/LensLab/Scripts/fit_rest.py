from pathlib import Path
import bpy,numpy as np,json
L=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(L/'QA/Extrinsics.fbx'),use_anim=False,use_image_search=False,ignore_leaf_bones=False,automatic_bone_orientation=False)
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE')
a=list(arm.data.bones)
print('ARM',arm.name,arm.scale,len(a),[o.name for o in a][:24])
for o in bpy.data.objects:
 if o.type=='MESH':print(o.name,len(o.data.vertices),len(o.vertex_groups),o.scale[:])
def p(b):return np.array(arm.matrix_world@arm.data.bones[b].head_local)
out={}
for side in ['l','r']:
 for finger in ['thumb','index','middle','ring','pinky']:
  tag=f'{finger}_03_{side}';par=f'{finger}_02_{side}'
  ids=[]
  for obj in bpy.data.objects:
   if obj.type!='MESH' or tag not in obj.vertex_groups:continue
   ix=obj.vertex_groups[tag].index
   ids.extend(np.array(obj.matrix_world@v.co) for v in obj.data.vertices if any(g.group==ix and g.weight>.51 for g in v.groups))
  if not ids:continue
  base=p(tag);axis=base-p(par);axis=axis/np.linalg.norm(axis);r=np.asarray(ids)-base
  radius=np.linalg.norm(r,axis=1);near=radius>np.percentile(radius,88)
  length=np.percentile(radius,98)
  out[tag]=[float(length),float(np.linalg.norm(base-p(par))),len(ids)]
  print(tag,out[tag],axis,'far axis',r[near].mean(0)/length)
(L/'QA/lengths.json').write_text(json.dumps(out,indent=1))

(L/'QA/names.json').write_text(json.dumps([str(b.name)for b in a]))
