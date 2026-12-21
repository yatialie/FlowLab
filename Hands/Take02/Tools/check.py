import bpy, math,numpy as np,sys
from pathlib import Path
from mathutils import Vector
L=Path("C:/FlowLab/Hands/Take02");bpy.ops.wm.open_mainfile(filepath=str(L/'Build/NightShift.blend'))
sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH';sc.display.shading.light='STUDIO';sc.display.shading.color_type='MATERIAL'
sc.display.shading.studio_light='paint.sl';sc.display.shading.show_cavity=True;sc.display.shading.cavity_type='WORLD'
sc.display.shading.show_shadows=True
sc.render.resolution_x=864;sc.render.resolution_y=486;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='JPEG'
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,20,-3));t=bpy.context.object;t.scale=(170,82,6)
m=bpy.data.materials.new('Wood');m.diffuse_color=(.116,.086,.066,1);t.data.materials.append(m)
bpy.ops.object.camera_add()
c=bpy.context.object;sc.camera=c;c.data.clip_start=.5;c.data.clip_end=700
p=np.load(L/'Build/motion.npz')
for f in map(int,sys.argv[sys.argv.index('--')+1:]):
 a=p['cams'][f];c.location=a[:3];c.rotation_euler=Vector(a[3:6]-a[:3]).to_track_quat('-Z','Y').to_euler();c.data.angle=math.radians(a[6]);sc.frame_set(f+1)
 sc.render.filepath=str(L/f'Review/b{f}.jpg');bpy.ops.render.render(write_still=True)

