import bpy,bmesh,sys,math
from mathutils import Vector, Matrix
from pathlib import Path
argv=sys.argv[sys.argv.index('--')+1:]; name=argv[0]
folder=Path('C:/FlowLab/Official/Results')/name
for side in ['l','r']:
 bpy.ops.wm.open_mainfile(filepath=str(folder/(name+'.blend')))
 scene=bpy.context.scene;cam=scene.camera
 arm=next(o for o in scene.objects if o.type=='ARMATURE')
 obj=next(o for o in scene.objects if o.type=='MESH')
 candidates=[v.name for v in obj.vertex_groups if v.name.endswith('_'+side) and v.name.startswith(('hand_','thumb_','index_','middle_','pinky_','ring_'))]
 ids={obj.vertex_groups[k].index for k in candidates}
 cut=[v.index for v in obj.data.vertices if sum(g.weight for g in v.groups if g.group in ids)<.12]
 bm=bmesh.new();bm.from_mesh(obj.data)
 bm.verts.ensure_lookup_table()
 bmesh.ops.delete(bm,geom=[bm.verts[i] for i in cut],context='VERTS')
 bm.to_mesh(obj.data);bm.free()
 assert len(obj.data.vertices)>100
 scene.render.resolution_x=520;scene.render.resolution_y=400;scene.render.resolution_percentage=100
 scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=96
 scene.display.render_aa='8';scene.display.shading.show_shadows=False
 scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='WORLD'
 scene.display.shading.color_type='SINGLE';scene.display.shading.single_color=(.55,.69,.78)
 scene.display.shading.studio_light='paint.sl';scene.view_settings.view_transform='Standard'
 cam.data.ortho_scale=.305;cam.data.clip_start=.01
 out=folder/('hand_'+side);out.mkdir(exist_ok=True)
 idx='_01_'+side
 for fr in range(1,scene.frame_end+1) if len(argv)==1 else [int(t) for t in argv[1:]]:
  scene.frame_set(fr)
  def pos(k):return arm.matrix_world@arm.pose.bones[k].head
  wrist=pos('hand_'+side)
  x=(pos('middle'+idx)-wrist).normalized()
  y=(pos('index'+idx)-pos('pinky'+idx)).normalized()
  z=x.cross(y).normalized()
  y=z.cross(x).normalized()
  sign=1 if side=='l' else -1
  right=x*sign
  toward=(z*sign-y*.65+right*.16*sign).normalized()
  up=toward.cross(right).normalized()
  origin=wrist+x*.081+z*.016*sign
  cam.matrix_world=Matrix.Translation(origin+toward*.7)@Matrix((up.cross(toward),up,toward)).transposed().to_4x4()
  scene.render.filepath=str(out/f'{fr:04d}.jpg')
  bpy.ops.render.render(write_still=True)

