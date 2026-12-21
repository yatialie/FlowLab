import bpy,mathutils,numpy as np
from mathutils import Vector,Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath='C:/FlowLab/Hands/Source/Hands.fbx',use_image_search=False, use_anim=False)
for o in bpy.context.scene.objects:
 print('OBJ',o.name,o.type,o.dimensions[:],o.matrix_world)
 if o.type=='ARMATURE':a=o
 if o.type=='MESH':print(len(o.data.vertices),[m.name for m in o.data.materials],len(o.vertex_groups));m=o
print('bones',len(a.data.bones))
def row(v):return np.round(100*np.array(a.matrix_world@v),2)
for b in a.data.bones:
 if b.name.endswith('_r') and any(key in b.name for key in ('hand','thumb','index','middle','pinky','ring','lowerarm','upperarm')): print(b.name,row(b.head_local),row(b.tail_local),b.parent.name)
bpy.ops.wm.save_as_mainfile(filepath='C:/FlowLab/Hands/Build/Template.blend')
