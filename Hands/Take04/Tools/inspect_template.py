from pathlib import Path
import bpy, numpy as np, collections
bpy.ops.wm.open_mainfile(filepath='C:/FlowLab/Hands/Build/Template.blend')
for o in bpy.context.scene.objects:
 if o.type=='MESH':
  me=o.data
  print(o.name,len(me.vertices),len(me.polygons),[m.name for m in me.materials])
  print([x.name for x in me.uv_layers],[(g.name,g.index) for g in o.vertex_groups if g.name.endswith('_r') and ('hand' in g.name or 'thumb' in g.name or 'index' in g.name)])
  print(collections.Counter(f.material_index for f in me.polygons))
  print('uv',[(k.name,np.array([x.uv[:] for x in k.data]).min(0),np.array([x.uv[:] for x in k.data]).max(0)) for k in me.uv_layers])
 if o.type=='ARMATURE': print(len(o.data.bones))
