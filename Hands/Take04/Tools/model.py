import sys,math,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from mathutils import Matrix,Vector,Quaternion
from surface_lib import *
from math import pi,cos,sin
config=sys.argv[sys.argv.index('--')+1:]
which=config[0];label=config[1];activeFile=D/(which+'.npz')
dat=dict(np.load(activeFile))
paperD=dat if 'flex' in dat else input0
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
s.render.fps=60;s.frame_start=1;s.frame_end=181
# Physical thickness preserved on both paper faces. One shared pose per pair of vertices.
t,tri=create_sheet(18);K=len(t)//2
rest=np.vstack([A,A*xflips[1],t[:K]*[1,1,0]])
names=[x+'_'+side for side in ['R','L'] for x in ['wrist','forearm']+[f+'0'+str(k) for f in ['Index','Middle','Ring','Little','Thumb'] for k in [1,2,3]]]
names+=['Paper_%03d'%k for k in range(K)]
par=[]
for h in (0,17):
 par.extend([h+1,-1])
 for j in range(5):par.extend([h,h+2+3*j,h+3+3*j])
par+=[-1]*K
P=np.concatenate([dat['P'].reshape(181,34,3),np.array([Rpaper(i,rest[34:],paperD) for i in range(181)])],1)
P[:,:,2]+=.0775
Q=np.concatenate([dat['Q'].reshape(181,34,3,3),np.repeat(paperD['q'][:,None],K,axis=1)],1)
# Shared calibration for the UE game camera and the editable review file.
back=np.load(D/'cameras.npy')
head=(back[:,:2,:2]@np.array([640.,480.])+back[:,:2,2]-[640,480])
eye=np.zeros((181,8))
u=np.clip((F-495)/102,0,1);u=u*u*(3.-2.*u)
pos=np.array([.38,-33.0,46.3]);at=np.array([1.48,-1.62,.12])
eye[:,:3]=pos+[0,-.7,-1.15]*u[:,None]
eye[:,0]+=-.023*head[:,0]
eye[:,1]+=.022*head[:,1]
eye[:,2]+=.0032*head[:,0]
eye[:,3:6]=at+[-1.28,.66,3.12]*u[:,None]
eye[:,3]-=.014*head[:,0];eye[:,4]+=.007*head[:,1]
eye[:,6]=49.2;eye[:,7]=np.degrees(np.arctan2(back[:,1,0],back[:,0,0]))*.50
(L/'NightShift/Content/Timing/Pickup.csv').write_text(''.join(','.join('%.7f'%e for e in row)+'\n' for row in eye))
np.savez(D/(label+'-rig.npz'),P=P,Q=Q,A=rest,cam=eye)
(D/'bones.json').write_text(json.dumps(names))
def on(o):
 bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=o;o.select_set(True)
ad=bpy.data.armatures.new('Pickup_Arms');arm=bpy.data.objects.new('Armature',ad);s.collection.objects.link(arm)
on(arm);bpy.ops.object.mode_set(mode='EDIT')
root=ad.edit_bones.new('Root');root.head=(0,0,0);root.tail=(0,1,0)
for i in [1,0,*range(2,17),18,17,*range(19,len(names))]:
 b=ad.edit_bones.new(names[i]);b.head=rest[i];b.tail=rest[i]+[0,.55,0]
 b.parent=ad.edit_bones[names[par[i]]] if par[i]>=0 else root
bpy.ops.object.mode_set(mode='OBJECT')
palette={'Skin04':(.57,.308,.212),'Nail04':(.769,.48,.411),'Cuff04':(.035,.061,.076),'Ginkgo':(.61,.51,.18),'Seam':(.558,.467,.281)}
M={}
for name,col in palette.items():
 m=bpy.data.materials.new(name);m.diffuse_color=(*col,1);M[name]=m
def new(k,verts,faces,weights,offset,mat,uv,col=None,smooth=True,mir=False,uvwrap=False):
 print('create',k,flush=True)
 me=bpy.data.meshes.new(k);me.from_pydata(verts,[],[f[::-1] for f in faces] if mir else faces);me.update()
 o=bpy.data.objects.new(k,me);s.collection.objects.link(o);o.parent=arm
 l=me.uv_layers.new(name='UV')
 ch=me.color_attributes.new(name='Tint',type='BYTE_COLOR',domain='CORNER')
 ids=np.array([e.vertex_index for e in me.loops])
 uvs=np.asarray(uv,'f')[ids]
 if uvwrap:
  for f in me.polygons:
   slice0=uvs[f.loop_start:f.loop_start+f.loop_total,0]
   if np.ptp(slice0)>.5:slice0[slice0<.5]+=1.
 me.uv_layers[0].data.foreach_set('uv',uvs.ravel())
 if col is None:col=np.zeros((len(verts),4));col[:,3]=1
 me.color_attributes['Tint'].data.foreach_set('color',np.asarray(col,'f')[ids].ravel())
 if mat=='Skin04':
  v0=skin['V'];J=input0['J'];dirs=input0['E']
  g0=skin['W'].argmax(1)
  # Smooth joint-space coordinates and dorsal ridge response
  knuckle=np.full(len(v0),-1.);centre=np.zeros(len(v0));front=np.zeros(len(v0));distance=np.full(len(v0),100.);rough=np.zeros(len(v0))
  for axis in range(5):
   for part in range(3):
    ray=unit(dirs[axis,part]);dr=unit(np.cross(ray,[0,0,1])) if axis<4 else unit(np.cross([1,0,0],ray))
    w0=unit(np.cross(dr,ray))
    loc=v0-J[axis,part];rr=np.linalg.norm(loc,axis=1)
    valid=(rr<distance)&(g0>=2+3*axis)&(g0<=4+3*axis)
    distance[valid]=rr[valid];knuckle[valid]=part
    centre[valid]=((loc@ray)+.064*(loc@w0)**2)[valid]
    front[valid]=np.clip((loc@dr)*1.4,-1,1)[valid]
    rough[valid]=np.exp(-((loc@ray)[valid]/(.47 if part==0 else .365))**2)
  duv=np.stack([.5+v0[:,2]*.048,.31+v0[:,1]*.041],1)
  me.uv_layers.new(name='Rest');me.uv_layers['Rest'].data.foreach_set('uv',duv[ids].astype('f').ravel())
  # Discontinuities are resolved per face so creases never bridge two bones.
  ax=np.stack([.5+centre*.134,.5+.47*front],1)
  corner=ax[ids].copy()
  for fc in me.polygons:
   fs=np.array(fc.vertices)
   if np.ptp(knuckle[fs])>0:corner[fc.loop_start:fc.loop_start+fc.loop_total,0]=.92
  me.uv_layers.new(name='Fingers');me.uv_layers['Fingers'].data.foreach_set('uv',corner.astype('f').ravel())
  me.uv_layers.active_index=0
 if isinstance(weights,int):
  vg=o.vertex_groups.new(name=names[weights]);vg.add(list(range(len(verts))),1.,'REPLACE')
 else:
  for j in range(weights.shape[1]):
   vg=o.vertex_groups.new(name=names[offset+j])
   for i in np.flatnonzero(weights[:,j]>.0001):vg.add([int(i)],float(weights[i,j]),'REPLACE')
 me.materials.append(M[mat])
 if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
 mod=o.modifiers.new('Muscle','ARMATURE');mod.object=arm
 return o
for j in range(2):
 m=17*j;side='RL'[j]
 basic=skin['V']*xflips[j]
 new('Hand_'+side,basic,json.loads((D/'surface.json').read_text()),skin['W'],m,'Skin04',skin['uv']*.15,skin['col'],mir=bool(j))
 new('Nail_'+side,nail['V']*xflips[j],nail['faces'].tolist(),nail['W'],m,'Nail04',nail['uv'],nail['col'],mir=bool(j))
 def sleeve():
  vs=[];fs=[];uv=[];colors=[]
  # Continuous knit cuff. Radius fits the actual antebrachial cross sections.
  t0=np.r_[0.,.055,.115,.21,.33,.41,np.linspace(.49,4.25,40),np.linspace(4.30,6.15,20),np.linspace(6.28,16,54),np.linspace(16.35,37.,29)]
  num=156
  for i,d in enumerate(t0):
   for a in range(num):
    ang=2*pi*a/num
    ph=ang*(1-2*j)
    lip=min(1,d/.22)
    softness=np.clip((d-4.1)/2.5,0,1)
    z=2.75+d+.12*cos(2*ph-.46)*min(1,d+.6)+.08*cos(5*ph+d*.11)
    z+=softness*(.26*np.sin(ph-d*.39)+.47*np.cos(2*ph+.12*d))
    rib=.024*math.sin(52*ang)
    r1=2.175+.084*min(d,18.)+.024*max(0,d-18)
    r2=2.56+.083*min(d,18.)+.029*max(0,d-18)
    border=np.interp(d,[0,.055,.115,.21,.33,.42,3.7,4.25,4.46,4.6,4.8,5.3,5.95,6.3,7,10,18],[-.39,-.20,-.045,.102,.108,.083,.046,.087,.04,-.012,.056,.34,.52,.47,.37,.58,.57])
    ripple=softness*(.078*cos(3*ph+d*.72)+.147*sin(6*ph-.31*d)+.072*cos(13*ph+.43*d)+.213*sin(1.24*d+sin(3.*ph+.2*d)*1.32))
    R=border+rib*(1.-.82*softness)+ripple
    vs.append([(r1+R)*cos(ang),-z,(r2+R)*sin(ang)-.545-.062*min(d,6.)])
    uv.append([a/num,d*.05])
    # Two woven cream stripes, with a narrow copper thread.
    stripe=np.interp(d,[0,.41,.59,.69,.91,1.07,1.4,1.58,1.72,1.89,3.81,3.93,4.17,4.3,4.6],[0,0,.14,1,1,.05,0,.8,.8,0,0,.26,.26,0,0])
    colors.append([stripe,softness,np.clip(np.exp(-((d-4.67)/.07)**2),0,1),1])
    if i:
     old=(i-1)*num+a;nx=(i-1)*num+(a+1)%num;fs.append([old,nx,nx+num,old+num])
  new('Sleeve_'+side,vs,fs,m+1,0,'Cuff04',uv,colors,uvwrap=True)
 sleeve()
Nets=np.eye(K)[np.arange(2*K)%K]
pobj=new('Folded_note',t,tri.tolist(),Nets,34,'Ginkgo',t[:,:2]/S,None,True)
pobj.data.materials.append(M['Seam'])
for j in range(len(tri)-18*6,len(tri)):
 f=pobj.data.polygons[j];f.use_smooth=False;f.material_index=1
for e in pobj.data.edges:
 i,j=e.vertices
 if min(i,j)<K<=max(i,j):e.use_edge_sharp=True
mesh=[o for o in s.objects if o.type=='MESH'];on(mesh[0])
for o in mesh:o.select_set(True)
bpy.ops.object.join()
obj=bpy.context.object;obj.name='Hands_and_note'
print('Combined',len(obj.data.vertices),len(obj.data.polygons),len(ad.bones),[m.name for m in obj.data.materials],flush=True)
on(arm);obj.select_set(True)
opts=dict(use_selection=True,use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',use_custom_props=False,path_mode='STRIP')
bpy.ops.export_scene.fbx(filepath=str(D/('SK_'+label+'.fbx')),object_types={'ARMATURE','MESH'},bake_anim=False,mesh_smooth_type='FACE',colors_type='LINEAR',**opts)
on(arm)
for j,na in enumerate(names):
 b=arm.pose.bones[na];b.rotation_mode='QUATERNION';pa=par[j]
 q=Q[:,j] if pa<0 else Q[:,pa].transpose(0,2,1)@Q[:,j]
 tr=P[:,j]-rest[j] if pa<0 else (Q[:,pa].transpose(0,2,1)@(P[:,j]-P[:,pa])[:,:,None])[:,:,0]-rest[j]+rest[pa]
 hist=None
 for f,q0 in enumerate(q):
  qt=Matrix(q0).to_quaternion()
  if hist is not None and hist.dot(qt)<0:qt.negate()
  hist=qt
  if pa<0 or j<34:
   b.rotation_quaternion=qt;b.keyframe_insert('rotation_quaternion',frame=f+1,group=na)
  if pa<0 or f==0:b.location=tr[f];b.keyframe_insert('location',frame=f+1,group=na)
arm.animation_data.action.name='Pickup60'
s.frame_set(151)
bpy.ops.wm.save_as_mainfile(filepath=str(D/(label+'.blend')))
bpy.ops.export_scene.fbx(filepath=str(D/('AN_'+label+'.fbx')),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.,**opts)
print('EXPORTED',label,flush=True)