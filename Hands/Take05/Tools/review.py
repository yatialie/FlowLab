import bpy,json,sys,math,numpy as np
from mathutils import Vector,Quaternion
from pathlib import Path
L=Path(__file__).resolve().parents[1]
D=L/'Build'
label=sys.argv[-2];out=Path(sys.argv[-1])
bpy.ops.wm.open_mainfile(filepath=str(D/(label+'.blend')))
s=bpy.context.scene
arm=next(o for o in s.objects if o.type=='ARMATURE')
skin=next(o for o in s.objects if o.type=='MESH')
with bpy.data.libraries.load(str(L.parent/'Take03/Note/Build/Registry.blend')) as (a,b):b.objects=list(a.objects)
for o in b.objects:
 if o:s.collection.objects.link(o)
pal={'Oak':(.14,.065,.03),'Patina':(.09,.18,.19),'Green':(.06,.11,.095),'Black':(.025,.024,.022),'Blue':(.037,.086,.122),'Chrome':(.42,.52,.57),'Ruby':(.91,.025,.015),'Mint':(.36,.91,.78),'Tungsten':(1.,.68,.29),'Paper':(.72,.6,.43),'Ivory':(.82,.79,.6),'Ink':(.85,.71,.48),'Red':(.42,.046,.027),'Gunmetal':(.15,.165,.177),'Copper':(.6,.23,.07),'Lacquer':(.08,.12,.11),'Frost':(.33,.68,.92)}
for m in bpy.data.materials:
 key=m.name.partition('.')[0]
 if key in pal:m.diffuse_color=(*pal[key],1)
for name in ('Pocket','Liner','Card'):
 m=bpy.data.materials[name];m.use_nodes=True
 tex=m.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(D/('T_'+name+'.png')));tex.image.pack()
 m.node_tree.links.new(tex.outputs['Color'],m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
 tex.select=True;m.node_tree.nodes.active=tex
s.render.engine='BLENDER_WORKBENCH'
s.render.resolution_percentage=100;s.render.resolution_x=2560;s.render.resolution_y=1440
s.display.shading.light='STUDIO';s.display.shading.color_type='TEXTURE'
s.display.shading.studio_light='paint.sl';s.display.shading.show_cavity=True;s.display.shading.cavity_type='WORLD'
s.display.shading.show_shadows=True
s.frame_end=180
s.render.fps=30;s.render.fps_base=1.0
bpy.ops.object.camera_add();cam=bpy.context.object;cam.name='Eyes';s.camera=cam
cam.data.clip_start=.5;cam.data.clip_end=1250;cam.rotation_mode='QUATERNION'
prev=None
for j,row in enumerate(np.load(D/(label+'-rig.npz'))['cam']):
 cam.location=row[:3];q=(Vector(row[3:6])-cam.location).to_track_quat('-Z','Y')@Quaternion((0,0,1),math.radians(-row[7]))
 if prev and q.dot(prev)<0:q.negate()
 prev=q;cam.rotation_quaternion=q;cam.data.angle=math.radians(row[6])
 cam.keyframe_insert('location',frame=j+1);cam.keyframe_insert('rotation_quaternion',frame=j+1);cam.data.keyframe_insert('lens',frame=j+1)
for f,k in [(1,'伸手取信'),(24,'托住左下角'),(43,'寻找开口'),(66,'捏住卡片'),(76,'提起信封'),(99,'左手接稳'),(110,'换握'),(125,'抽卡'),(153,'脱离袋口'),(175,'分开两手')]:
 s.timeline_markers.new(k,frame=f)
bpy.ops.object.select_all(action='DESELECT')
s.frame_set(141)
s.sync_mode='FRAME_DROP'
for screen in bpy.data.screens:
 for ar in screen.areas:
  if ar.type=='VIEW_3D':
   space=ar.spaces.active;space.clip_start=.35;space.clip_end=1250;space.region_3d.view_perspective='CAMERA';space.region_3d.view_camera_zoom=15
   space.overlay.show_overlays=False;space.shading.type='SOLID';space.shading.light='STUDIO';space.shading.color_type='TEXTURE'
   space.shading.studio_light='paint.sl';space.shading.show_cavity=True;space.shading.cavity_type='WORLD'
s.render.filepath='//Preview/'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Letter.blend'),compress=True)
print('REVIEW OK',len(arm.data.bones),len(skin.data.vertices),len(s.timeline_markers),len(s.objects))


