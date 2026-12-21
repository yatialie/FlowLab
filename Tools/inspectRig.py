import bpy,addon_utils
from pathlib import Path
print('user',bpy.utils.resource_path('USER'))
assert 'FlowLab' in bpy.utils.resource_path('USER')
bpy.ops.preferences.addon_install(filepath='C:/FlowLab/Tools/FlowHMR_2_MMR_v1.3.1.zip')
bpy.ops.preferences.addon_enable(module='mmr_motion_bridge')
print('MMR',addon_utils.check('mmr_motion_bridge'))
bpy.ops.wm.save_userpref()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath='C:/FlowLab/Rig/Manny.fbx',use_anim=False)
for o in bpy.context.scene.objects:
 print(o.name,o.type,list(o.dimensions),o.matrix_world)
 if o.type=='ARMATURE':
  for b in o.data.bones: print(b.name,b.parent.name if b.parent else '---',*[round(x,3) for x in o.matrix_world@b.head_local])

