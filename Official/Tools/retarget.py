"""Blender 4.5 | FlowHMR axis angles to UE5 Manny. Run with -- <result.npz> <name>"""
import bpy,numpy as np,sys,math,os,json
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
L=Path('C:/FlowLab/Official')
src,name=sys.argv[sys.argv.index('--')+1:][:2]
out=L/'Results'/name
out.mkdir(exist_ok=True,parents=True)
data=np.load(src,allow_pickle=False)
poses=data['poses'].reshape(-1,52,3)
trans=data['trans'].astype(float)
n=len(trans);assert len(poses)==n and n>4
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=30;scene.frame_start=1;scene.frame_end=n
scene.render.resolution_x=960;scene.render.resolution_y=960;scene.render.resolution_percentage=100
scene.unit_settings.system='METRIC'
bpy.ops.import_scene.fbx(filepath=str(L.parent/'Rig/Manny.fbx'),use_anim=False,use_image_search=False)
scene.render.fps=30;scene.render.fps_base=1.;scene.frame_start=1;scene.frame_end=n
arm=next(o for o in scene.objects if o.type=='ARMATURE')
mesh=next(o for o in scene.objects if o.type=='MESH')
for o in [arm,mesh]:
 if o.parent and o.parent.type=='EMPTY':
  w=o.matrix_world.copy();o.parent=None;o.matrix_world=w
for o in list(scene.objects):
 if o.type=='EMPTY':bpy.data.objects.remove(o,do_unlink=True)
arm.show_in_front=False;arm.data.display_type='STICK'
B=arm.pose.bones
srcidx={'pelvis':0,'spine_01':3,'spine_02':3,'spine_03':6,'spine_04':9,'spine_05':9,'neck_01':12,'neck_02':12,'head':15}
half={'spine_01','spine_02','spine_04','spine_05','neck_01','neck_02'}
adj={}
ref=str(data['body_reference'].item()) if 'body_reference' in data else 'male'
if ref not in ('male','female','neutral'):ref='male'
refpath=Path(__file__).parent/(ref+'-reference.npy')
if not refpath.is_file():refpath=Path(__file__).parent/'male-reference.npy'
J=np.load(refpath,allow_pickle=False)
def diff(a,b):
 return (B[b].bone.head_local-B[a].bone.head_local).normalized()
for i,side in enumerate(['_l','_r']):
 s=1-2*i
 for j,base in enumerate(('thigh','calf','foot','ball','clavicle','upperarm','lowerarm','hand')):
  srcidx[base+side]=[1,4,7,10,13,16,18,20][j]+i
 for bone,child,target in [('upperarm','lowerarm',(s,-.03,-.02)),('lowerarm','hand',(s,-.06,0)),('thigh','calf',(s*.01,-.04,-1)),('calf','foot',(s*.01,.09,-1))]:
  adj[bone+side]=diff(bone+side,child+side).rotation_difference(Vector(target).normalized())
 # Align the hand's metacarpals with the T rest, palm toward ground.
 axis=diff('hand'+side,'middle_01'+side)
 across=(B['index_01'+side].bone.head_local-B['pinky_01'+side].bone.head_local).normalized()
 q=axis.rotation_difference(Vector((s,0,0)))
 v=q@across;v.x=0
 adj['hand'+side]=v.normalized().rotation_difference(Vector((0,-1,0)))@q
 for d,f in enumerate(('index','middle','pinky','ring','thumb')):
  # Metacarpals inherit the wrist transform, so do not rotate the base twice.
  palm=adj['hand'+side]
  adj[f+'_metacarpal'+side]=palm
  for j in range(3):
   k=f+'_0'+str(j+1)+side
   if k not in B:continue
   ji=22+i*15+d*3+j
   srcidx[k]=ji
   if j<2:
    direction=diff(k,f+'_0'+str(j+2)+side)
    target=Vector(J[ji+1]-J[ji]).normalized()
    adj[k]=(palm@direction).rotation_difference(target)@palm
   else:
    adj[k]=adj[f+'_02'+side]
 if ('hand'+side) in adj:print('PALM',side,adj['hand'+side])
def rot(v):
 vec=Vector(v);q=Quaternion(vec.normalized(),vec.length) if vec.length>1e-7 else Quaternion()
 return Y@q@Y.inverted()
Y=Quaternion((1,0,0),math.pi/2)
ident=Quaternion()
rest={b.name:b.bone.matrix_local.to_quaternion() for b in B}
items=[b for b in B if b.name in srcidx]
hist={}
for b in B:b.rotation_mode='QUATERNION'
def bake(b,q,frame):
 if b.name in hist and hist[b.name].dot(q)<0:q.negate()
 b.rotation_quaternion=q;hist[b.name]=q.copy()
 b.keyframe_insert('rotation_quaternion',frame=frame,group=b.name)
# Map source joint deltas in reference space. Twist bones inherit their parents.
for t,row in enumerate(poses):
 glob={};R=[rot(v) for v in row]
 for b in B:
  k=b.name;parent=b.parent.name if b.parent else None
  par=glob.get(parent,ident)
  if k not in srcidx:glob[k]=par;continue
  r=R[srcidx[k]]
  if k in half:r=ident.slerp(r,.5)
  glob[k]=par@r
  delta=adj.get(parent,ident).inverted()@r@adj.get(k,ident)
  bake(b,rest[k].inverted()@delta@rest[k],t+1)
 p=B['pelvis'];loc=Vector((trans[t,0]-trans[0,0],-trans[t,2]+trans[0,2],0))
 p.location=rest['pelvis'].inverted()@(loc*100)
 p.keyframe_insert('location',frame=t+1,group='pelvis')
act=arm.animation_data.action;act.name=name
def footz():
 return [min((arm.matrix_world@B['ball'+s].head).z-.008,(arm.matrix_world@B['foot'+s].head).z-.082) for s in ('_l','_r')]
feet=[]
for t in range(n):
 scene.frame_set(t+1);feet.append(footz())
feet=np.array(feet)
dz=trans[:,1]-np.median(trans[:,1])
guess=feet.min(1)+dz
dz-=np.percentile(guess,15)
gap=feet.min(1)+dz
# Continuous support clamp with preserved flight. Resolve only small gaps.
bias=-np.minimum(gap,0)-np.maximum(gap,0)*np.exp(-np.maximum(gap,0)**2/.0035)
dz+=np.convolve(np.pad(bias,2,mode='edge'),np.array([1,2,3,2,1])/9,'valid')
dz-=np.minimum(feet.min(1)+dz,0)
for t in range(n):
 scene.frame_set(t+1)
 p=B['pelvis']
 pos=Vector((trans[t,0]-trans[0,0],-trans[t,2]+trans[0,2],dz[t]))
 p.location=rest['pelvis'].inverted()@(pos*100)
 p.keyframe_insert('location',frame=t+1,group='pelvis')
bpy.context.view_layer.update()
# This take shows both feet planted throughout. Analytic, pole-preserving two-bone IK.
if name=='Squat' and Path(src).stem=='Squat_seed0' and n==222:
 sides=['_l','_r'];targets={};hist.clear()
 for side in sides:
  samples=[]
  for fr in range(1,n+1):
   scene.frame_set(fr);samples.append(list(B['foot'+side].head))
  target=Vector(np.median(samples,0));target.z=8.2
  scene.frame_set(1)
  q=B['foot'+side].matrix.to_quaternion()
  local=rest['foot'+side].inverted()@(B['ball'+side].bone.head_local-B['foot'+side].bone.head_local)
  foot=q@local
  flat=Vector((foot.x,foot.y,0)).normalized()*math.sqrt(foot.length**2-7.4**2);flat.z=-7.4
  targets[side]=(target,foot.rotation_difference(flat)@q)
 def orient(b,dq,frame):
  m=b.matrix.copy()
  b.matrix=Matrix.LocRotScale(m.translation,dq,m.to_scale())
  bake(b,b.rotation_quaternion.copy(),frame)
  bpy.context.view_layer.update()
 for fr in range(1,n+1):
  scene.frame_set(fr)
  lower=0
  for side in sides:
   h,k,a=[B[t+side].head.copy() for t in ('thigh','calf','foot')]
   off=h-targets[side][0]
   reach=(h-k).length+(k-a).length-.045
   lower=max(lower,off.z-math.sqrt(max(1,reach**2-off.x**2-off.y**2)))
  if lower>0:
   p=B['pelvis'];p.location-=rest['pelvis'].inverted()@Vector((0,0,lower))
   p.keyframe_insert('location',frame=fr,group='pelvis');bpy.context.view_layer.update()
  for side in sides:
   hip,knee,ankle=[B[t+side] for t in ('thigh','calf','foot')]
   h,k,a=[b.head.copy() for b in (hip,knee,ankle)]
   target,rotQ=targets[side];d=(target-h).normalized()
   pole=(k-h).normalized()+(k-a).normalized()
   pole=(pole-d*pole.dot(d)).normalized()
   l1=(k-h).length;l2=(a-k).length;l=(target-h).length
   along=(l1*l1+l*l-l2*l2)/(2*l)
   newk=h+along*d+math.sqrt(max(0,l1*l1-along*along))*pole
   orient(hip,(k-h).rotation_difference(newk-h)@hip.matrix.to_quaternion(),fr)
   orient(knee,(ankle.head-knee.head).rotation_difference(target-knee.head)@knee.matrix.to_quaternion(),fr)
   orient(ankle,rotQ,fr)
   bake(B['ball'+side],Quaternion(),fr)
def keyaux(k,tr,t):
 b=B[k];b.matrix=tr.copy();q=b.rotation_quaternion.copy();bake(b,q,t+1);b.keyframe_insert('location',frame=t+1,group=k)
xyz=[];ground=[];axes=[]
for t in range(n):
 scene.frame_set(t+1)
 for s in ['_l','_r']:keyaux('ik_foot'+s,B['foot'+s].matrix,t)
 keyaux('ik_hand_gun',B['hand_r'].matrix,t)
 bpy.context.view_layer.update()
 for s in ['_l','_r']:keyaux('ik_hand'+s,B['hand'+s].matrix,t)
 keyaux('center_of_mass',B['pelvis'].matrix,t)
 axes.append([list(B[k].matrix.to_quaternion()) for k in srcidx])
 xyz.append([list(arm.matrix_world@B[k].head) for k in srcidx]);ground.append(footz())
xyz=np.array(xyz);ground=np.array(ground)
assert np.isfinite(xyz).all()
print('range',xyz.min((0,1)),xyz.max((0,1)))
info=dict(clip=name,input=src,frames=n,rate=30,mapped=len(srcidx),minZ=float(ground.min()),maxGap=float(ground.min(1).max()),maxDisplacement=float(np.linalg.norm(np.diff(xyz,axis=0),axis=2).max()),min=xyz.min((0,1)).tolist(),max=xyz.max((0,1)).tolist())
(out/'check.json').write_text(json.dumps(info,indent=2))
np.savez(out/'tracked.npz',bones=list(srcidx),xyz=xyz,ground=ground,axes=axes)
for idx,slot in enumerate(mesh.material_slots):
 mat=bpy.data.materials.new('Graphite' if idx else 'Frost');mat.diffuse_color=[(.63,.74,.81,1),(.09,.2,.3,1)][idx%2]
 slot.material=mat
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=arm;arm.select_set(True)
scene.frame_set(1)
bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,object_types={'ARMATURE'},use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0.,bake_anim_step=1.,use_custom_props=False)
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_cavity=True
scene.display.shading.show_shadows=True
scene.display.shading.background_type='WORLD'
scene.world=bpy.data.worlds.new('Studio');scene.world.color=(.048,.067,.092)
bpy.ops.object.camera_add()
cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO'
cen=Vector((xyz.max((0,1))+xyz.min((0,1)))/2);cen.z=.90
cam.location=cen+Vector((1.7,-6,1.15));cam.rotation_euler=(cen-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.ortho_scale=max(2.28,float(np.ptp(xyz[:,:,0]))+1,float(xyz[:,:,2].max()+.6))
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False
bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=arm
bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
print('SAVED',info)
