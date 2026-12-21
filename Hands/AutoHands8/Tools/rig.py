import sys,math,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from mathutils import Matrix,Vector,Quaternion
from surface import *
from math import pi,cos,sin
label='Contour8'
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.unit_settings.system='METRIC';s.unit_settings.scale_length=.01
s.render.fps=30;s.frame_start=1;s.frame_end=2
(D/'bones.json').write_text(json.dumps(names))
def on(o):
 bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=o;o.select_set(True)
ad=bpy.data.armatures.new('Auto_Hands');arm=bpy.data.objects.new('Armature',ad);s.collection.objects.link(arm)
on(arm);bpy.ops.object.mode_set(mode='EDIT')
root=ad.edit_bones.new('Root');root.head=(0,0,0);root.tail=(0,1,0)
for i in [1,0,*range(2,per_arm),per_arm+1,per_arm,*range(per_arm+2,len(names))]:
 b=ad.edit_bones.new(names[i]);b.head=rest[i];b.tail=rest[i]+[0,.55,0]
 b.parent=ad.edit_bones[names[par[i]]] if par[i]>=0 else root
bpy.ops.object.mode_set(mode='OBJECT')
palette={'Skin04':(.57,.308,.212),'Nail04':(.769,.48,.411),'Cuff04':(.035,.061,.076)}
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
  g0=Wold.argmax(1)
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
 m=per_arm*j;side='RL'[j]
 basic=skin['V']*xflips[j]
 new('Hand_'+side,basic,json.loads((D/'surface.json').read_text()),skin['W'],m,'Skin04',skin['uv']*.15,skin['col'],mir=bool(j))
 new('Nail_'+side,nail['V']*xflips[j],nail['faces'].tolist(),nail['W'],m,'Nail04',nail['uv'],nail['col'],mir=bool(j))
 def sleeve():
  vs=[];fs=[];uv=[];colors=[]
  # Continuous knit cuff. Radius fits the actual antebrachial cross sections.
  t0=np.r_[0.,.055,.115,.21,.33,.41,np.linspace(.49,4.25,40),np.linspace(4.30,6.15,20),np.linspace(6.28,16,54),np.linspace(16.35,63.,52)]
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
    r1=2.175+.084*min(d,18.)+.024*min(12.,min(12.,max(0,d-18)))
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
mesh=[o for o in s.objects if o.type=='MESH'];on(mesh[0])
for o in mesh:o.select_set(True)
bpy.ops.object.join()
obj=bpy.context.object;obj.name='Hands'
print('Combined',len(obj.data.vertices),len(obj.data.polygons),len(ad.bones),[m.name for m in obj.data.materials],flush=True)
on(arm);obj.select_set(True)
opts=dict(use_selection=True,use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',use_custom_props=False,path_mode='STRIP')
bpy.ops.export_scene.fbx(filepath=str(D/('SK_'+label+'.fbx')),object_types={'ARMATURE','MESH'},bake_anim=False,mesh_smooth_type='FACE',colors_type='LINEAR',**opts)

on(arm)
s.render.resolution_x=1920;s.render.resolution_y=1080;s.render.resolution_percentage=100
camera=bpy.data.cameras.new('FirstPerson');camera.sensor_fit='HORIZONTAL'
co=bpy.data.objects.new('Camera',camera);s.collection.objects.link(co);s.camera=co
co.rotation_euler=(pi/2,0,0)
bpy.ops.wm.save_as_mainfile(filepath=str(D/(label+'.blend')))
print('RIG',len(names),flush=True)