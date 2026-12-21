"""Single pair, camera-space. Preview only. Uses joints estimated by FAH, not a prediction of the prop position."""
import bpy,bmesh,math,sys,json,numpy as np
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
root=Path(__file__).resolve().parents[1]
src=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if src.is_dir():src=src/'hands.jsonl'
frames=[json.loads(line) for line in open(src,encoding='utf8') if line.strip()]
N=len(frames);assert N>=2
rate=1/np.median(np.diff([x['t'] for x in frames]))
bpy.ops.wm.open_mainfile(filepath=str(root/'Build/NightShift.blend'))
s=bpy.context.scene
a=next(o for o in s.objects if o.type=='ARMATURE')
o=next(o for o in s.objects if o.type=='MESH')
a.animation_data_clear()
for ac in list(bpy.data.actions):bpy.data.actions.remove(ac)
bm=bmesh.new();bm.from_mesh(o.data)
bm.verts.ensure_lookup_table()
bad=[v.index for v in o.data.vertices if any(o.vertex_groups[g.group].name in ['Barrel','Plunger'] and g.weight>.1 for g in v.groups) or (v.co.y < -8 and any(o.data.materials[f.material_index].name=='Skin' for f in bm.verts[v.index].link_faces))]
bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm,geom=[bm.verts[i] for i in bad],context='VERTS')
bm.to_mesh(o.data);bm.free()
d=np.load(root/'Build/motion.npz')
J=d['J'];dirs=d['dirs']
s.render.fps=round(rate);s.render.fps_base=round(rate)/rate;s.frame_start=1;s.frame_end=N
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.engine='BLENDER_WORKBENCH'
s.display.shading.light='STUDIO';s.display.shading.studio_light='paint.sl'
s.display.shading.color_type='MATERIAL';s.display.shading.show_cavity=True;s.display.shading.cavity_type='WORLD'
s.display.shading.show_shadows=True
def norm(v):
 n=np.linalg.norm(v)
 return v/n if n>1.e-7 else np.array([0,1,0])
def basis(L,R,I,P):
 y=norm((L+R)*.5);x=norm(np.cross(y,I-P));z=np.cross(x,y)
 return np.stack([x,y,z],1)
history={}
def write(bname,f,Q,t=None):
 b=a.pose.bones[bname];b.rotation_mode='QUATERNION'
 q=Matrix(Q).to_quaternion()
 if bname in history and history[bname].dot(q)<0:q.negate()
 history[bname]=q.copy();b.rotation_quaternion=q;b.keyframe_insert('rotation_quaternion',frame=f+1,group=bname)
 if t is not None:b.location=t;b.keyframe_insert('location',frame=f+1,group=bname)
def between(d0,d1):
 return np.array(Vector(d0).rotation_difference(Vector(d1)).to_matrix())
for right in (False,True):
 side='_R' if right else '_L';sign=1 if right else -1
 mirror=np.diag([sign,1,1]);ctrl=np.zeros((N,21,3),'d');vis=[]
 for f,data in enumerate(frames):
  cand=[h for h in data['hands'] if bool(h['is_right'])==right and np.isfinite(h['joints3d']).all()]
  if not cand:continue
  h=max(cand,key=lambda h:h['score'])
  xyz=np.array(h['joints3d'])[:,[0,2,1]]*[100,100,-100]
  if np.linalg.norm(xyz[9]-xyz[0])<2:continue
  ctrl[f]=xyz;vis.append(f)
 if len(vis)<2:
  write('forearm'+side,0,np.eye(3),[0,-200,0]);continue
 raw=ctrl.reshape(N,-1)
 for j in range(raw.shape[1]):raw[:,j]=np.interp(np.arange(N),vis,raw[vis,j])
 for _ in range(2):
  ctrl[1:-1]=.25*ctrl[:-2]+.5*ctrl[1:-1]+.25*ctrl[2:]
 print('SIDE',side,len(vis),N)
 for f,hand in enumerate(ctrl):
  t=hand[0].copy()
  rel=hand-t
  Q=basis(rel[9],rel[13],rel[5],rel[17])
  assert np.linalg.det(Q)>.99
  axis=-Q[:,1]
  elbow=norm(np.array([sign*32,12.,-30])-t)
  front=norm(axis*.54+elbow*.46)
  fore=between(axis,front)@Q
  write('forearm'+side,f,fore,t)
  write('wrist'+side,f,fore.T@Q)
  for i,base in enumerate([5,9,13,17,1]):
   parent=Q
   for j in range(3):
    direction=norm(hand[base+j+1]-hand[base+j])
    v=mirror@norm(dirs[i,j])
    C=between(parent@v,direction)@parent
    name=['Index','Middle','Ring','Little','Thumb'][i]+'0'+str(j+1)+side
    write(name,f,parent.T@C)
    parent=C
a.animation_data.action.name='FAH camera space'
s.frame_set(max(1,N//2))
bpy.ops.object.camera_add(location=(0,0,0),rotation=(math.pi/2,0,0))
cam=bpy.context.object;cam.name='Source approx';s.camera=cam
cam.data.clip_start=.15;cam.data.clip_end=1000;cam.data.angle=math.radians(53)
for ar in bpy.context.screen.areas:
 if ar.type=='VIEW_3D':
  k=ar.spaces.active;k.region_3d.view_perspective='CAMERA';k.overlay.show_overlays=False
  k.shading.type='SOLID';k.shading.color_type='MATERIAL';k.shading.studio_light='paint.sl';k.shading.show_cavity=True
s.sync_mode='FRAME_DROP'
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(src.parent/'Hands.blend'),compress=True)
s.render.image_settings.file_format='JPEG'
s.render.filepath=str(src.parent/'Hands.jpg');bpy.ops.render.render(write_still=True)
print('FAH RETARGET OK',N)
