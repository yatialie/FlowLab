import bpy,addon_utils
from pathlib import Path
assert 'FlowLab' in bpy.utils.resource_path('USER')
for mod in ['rigify','bl_ext.user_default.mmd_tools','MikuMikuRig','mmr_motion_bridge']:
 try:
  bpy.ops.preferences.addon_enable(module=mod)
  print('ENABLED',mod,addon_utils.check(mod))
 except Exception as e:print('FAILED',mod,e)
bpy.ops.wm.save_userpref()

