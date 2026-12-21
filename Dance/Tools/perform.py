import bpy,numpy as np,math,json,sys
from mathutils import Vector,Matrix,Quaternion
from pathlib import Path
L=Path('C:/FlowLab/Dance')
bpy.ops.wm.open_mainfile(filepath=str(L/'Body.blend'))
a=bpy.data.objects['Root'];m=bpy.data.objects['Aster'];B=a.pose.bones
s=bpy.context.scene;s.render.fps=30;s.render.fps_base=1
d=np.load(L/'Source/Dance.npz')
poses=d['poses'].reshape(-1,52,3);n=len(poses)
T=d['trans'].astype(float)
fc=np.clip(d['foot_contacts'],0,1)
s.frame_start=1;s.frame_end=n
J=np.load('C:/FlowLab/Official/Tools/female-reference.npy')
idx={'Hips':0,'Spine02':3,'Spine01':6,'Spine':9,'neck':12,'Head':15}
q0=Quaternion();corr={}
for i,side in enumerate(['Left','Right']):
 for stem,j in zip(['UpLeg','Leg','Foot','ToeBase','Shoulder','Arm','ForeArm','Hand'],[1,4,7,10,13,16,18,20]):
  idx[side+stem]=j+i
 for parent,child in [('Arm','ForeArm'),('ForeArm','Hand'),('UpLeg','Leg'),('Leg','Foot')]:
  key=side+parent;end=side+child
  uv=(B[end].bone.head_local-B[key].bone.head_local).normalized()
  dest=Vector(J[idx[end]]-J[idx[key]]).normalized()
  corr[key]=uv.rotation_difference(dest)
 sign=1-2*i
 hv=Vector((.031*sign,-.026,-.169)).normalized()
 q=hv.rotation_difference(Vector((sign,0,0)))
 v=q@Vector((0,-1,0));v.x=0.
 corr[side+'Hand']=v.normalized().rotation_difference(Vector((0,-1,0)))@q
 corr[side+'Foot']=Quaternion((0,0,1),.06*sign)
 corr[side+'ToeBase']=corr[side+'Foot']
A=Quaternion((1,0,0),math.pi/2)
rest={p.name:p.bone.matrix_local.to_quaternion() for p in B}
for b in B:b.rotation_mode='QUATERNION'
hist={}
def smooth(arr,w):
 return np.column_stack([np.convolve(np.pad(x,len(w)//2,mode='edge'),np.array(w)/sum(w),'valid') for x in arr.T])
T=smooth(T,[.12,.76,.12])
for p in B:
 k=p.name
 if k not in idx:continue
 quats=[]
 for t in range(n):
  v=Vector(poses[t,idx[k]])
  q=A@Quaternion(v.normalized(),v.length)@A.inverted() if v.length>.000001 else q0
  if k.endswith('Hand'):q=q0.slerp(q,.79)
  if k.endswith('Shoulder'):q=q0.slerp(q,.78)
  if k.endswith('ToeBase'):q=q0.slerp(q,.65)
  if k=='Head':q=q0.slerp(q,.93)
  par=p.parent.name if p.parent else None
  delta=corr.get(par,q0).inverted()@q@corr.get(k,q0)
  quat=rest[k].inverted()@delta@rest[k]
  if quats and quat.dot(Quaternion(quats[-1]))<0:quat.negate()
  quats.append(list(quat))
 qs=smooth(np.array(quats),[1,3,1] if k.endswith('Hand') or k in ['Head','neck'] else [.13,.74,.13])
 for j,q in enumerate(qs):
  p.rotation_quaternion=Quaternion(q).normalized()
  p.keyframe_insert('rotation_quaternion',frame=j+1,group=k)
h=B['Hips'];r=rest['Hips'].inverted()
def pelvis(t,pos):
 h.location=r@Vector(pos);h.keyframe_insert("location",frame=t+1,group='Hips')
# Fit contact to skinned bare soles instead of using ankle pivots as the floor.
weights=np.load(L/'bindweights.npy');vertices=np.load(L/'RigData.npz')['verts']*100
g=[vg.name for vg in m.vertex_groups]
out=[]
feet=[]
P=np.column_stack((T[:,0],-T[:,2],T[:,1]))*95
P[:,:2]-=(np.max(P[:,:2],0)+np.min(P[:,:2],0))*.5
P[:,2]-=np.median(P[:,2])
for i,side in enumerate(('Left','Right')):
 ix=np.where((vertices[:,2]<10.8)&(vertices[:,0]*(-1)**i>0))[0]
 ix=np.unique(np.round(vertices[ix],2),axis=0,return_index=True)[1][::3]
 ix=np.where((vertices[:,2]<10.8)&(vertices[:,0]*(-1)**i>0))[0][ix]
 feet.append([(bone,np.c_[vertices[ix],np.ones(len(ix))]*weights[ix,j:j+1]) for j,bone in enumerate(g) if np.max(weights[ix,j])>.001])
inv={b.name:b.bone.matrix_local.inverted() for b in B}
for t in range(n):
 s.frame_set(t+1);row=[]
 for foot in feet:
  sw=sum((vv@np.array(B[k].matrix@inv[k]).T)[:,:3] for k,vv in foot)
  row.append(sw[:,2].min())
 out.append(row)
sole=np.array(out);low=sole.min(1)
support=fc.max(1)>.5
gap=low+P[:,2];datum=np.median(gap[support]) if support.any() else np.percentile(gap,15)
P[:,2]-=datum
gap=low+P[:,2]
flight=np.maximum(gap,0)
flight=np.where(support,0,flight*(1-np.exp(-flight**2/8)))
y=-low+flight
P[:,2]=np.maximum(smooth(y[:,None],[.2,.6,.2])[:,0],-low)+.025
for t in range(n):pelvis(t,P[t])
# Motion-space arm clearance correction. Preserve the global wrist orientation.
adjust=np.load(L/'Review/shoulders.npy')
for t in range(n):
 s.frame_set(t+1)
 for i,side in enumerate(['Left','Right']):
  adj=Matrix(adjust[t,i].tolist())
  if adj.to_quaternion().angle<1.e-5:continue
  up=B[side+'Arm'];hand=B[side+'Hand']
  q_wrist=hand.matrix.to_quaternion()
  old=up.rotation_quaternion.copy()
  up.matrix=Matrix.LocRotScale(up.head,adj.to_quaternion()@up.matrix.to_quaternion(),Vector((1,1,1)))
  if old.dot(up.rotation_quaternion)<0:up.rotation_quaternion.negate()
  up.keyframe_insert('rotation_quaternion',frame=t+1,group=up.name)
  bpy.context.view_layer.update()
  old=hand.rotation_quaternion.copy()
  hand.matrix=Matrix.LocRotScale(hand.head,q_wrist,Vector((1,1,1)))
  if old.dot(hand.rotation_quaternion)<0:hand.rotation_quaternion.negate()
  hand.keyframe_insert('rotation_quaternion',frame=t+1,group=hand.name)
# Separate the hand paths where they pass in front of one another.
for t in range(325,371):
 s.frame_set(t+1)
 delta=6.6*math.exp(-.5*((t-337)/3.5)**2)+6.9*math.exp(-.5*((t-357)/4.3)**2)
 upper,lower,palm=[B[k] for k in ('LeftArm','LeftForeArm','LeftHand')]
 h,e,w=[b.head.copy() for b in (upper,lower,palm)]
 wr=palm.matrix.to_quaternion();goal=w+Vector((0,-delta,0))
 axis=(goal-h).normalized()
 pole=(e-h)-axis*(e-h).dot(axis);pole.normalize()
 l1=(e-h).length;l2=(w-e).length;ln=min((goal-h).length,l1+l2-.015)
 along=(ln*ln+l1*l1-l2*l2)/(2*ln)
 elbow=h+axis*along+pole*math.sqrt(max(0,l1*l1-along*along))
 for bone in (upper,lower,palm):
  old=bone.rotation_quaternion.copy()
  if bone==upper:q=(e-h).rotation_difference(elbow-h)@upper.matrix.to_quaternion()
  elif bone==lower:q=(palm.head-lower.head).rotation_difference(goal-lower.head)@lower.matrix.to_quaternion()
  else:q=wr
  bone.matrix=Matrix.LocRotScale(bone.head,q,Vector((1,1,1)))
  if old.dot(bone.rotation_quaternion)<0:bone.rotation_quaternion.negate()
  bone.keyframe_insert('rotation_quaternion',frame=t+1,group=bone.name)
  bpy.context.view_layer.update()
a.animation_data.action.name='Afterglow'
X=[];axes=[]
for t in range(n):
 s.frame_set(t+1)
 X.append([list(B[k].head) for k in idx]);axes.append([list(B[k].matrix.to_quaternion()) for k in idx])
X=np.array(X)
print('bounds',X.min((0,1)),X.max((0,1)),'ground',np.percentile(low+P[:,2],[0,50,80,95,100]))
np.savez(L/'Review/tracked.npz',xyz=X*.01,bones=list(idx),axes=axes,feet=sole+P[:,2:3],contact=fc)
s.frame_set(1)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=a;a.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(L/'FBX'/'AN_Solar.fbx'),use_selection=True,object_types={'ARMATURE'},use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0.,bake_anim_step=1.,use_custom_props=False)
s.render.engine='BLENDER_WORKBENCH';s.render.resolution_x=860;s.render.resolution_y=960;s.render.resolution_percentage=100
s.display.shading.light='STUDIO';s.display.shading.color_type='TEXTURE';s.display.shading.studio_light='paint.sl'
s.display.shading.background_type='WORLD'
s.world=bpy.data.worlds.new('Studio');s.world.color=(.025,.035,.052)
bpy.ops.object.camera_add(location=(0,-540,103))
cam=bpy.context.object;s.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=240
cam.rotation_euler=(Vector((0,0,89))-cam.location).to_track_quat('-Z','Y').to_euler()
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=a
s.view_settings.view_transform='Standard'
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=95
s.frame_set(144)
bpy.ops.wm.save_as_mainfile(filepath=str(L/'Afterglow.blend'))
for t in [1,40,65,83,113,140,156,186,220,250,277,301,324,362,393,427,453,478]:
 s.frame_set(t);s.render.filepath=str(L/f'Review/f{t:03d}.jpg');bpy.ops.render.render(write_still=True)

