import bpy,bmesh,json,sys,numpy as np,math
from pathlib import Path
from math import pi,cos,sin
from mathutils import Vector,Matrix,Quaternion
L=Path('C:/FlowLab/Hands/Take03');D=L/'Build'
globals().update(dict(np.load(D/'motion.npz')))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
sc.render.fps=60;sc.frame_start=1;sc.frame_end=len(P)
palette={'Skin':(.56,.29,.19),'Storm':(.035,.081,.10),'Rib':(.028,.044,.057),'Copper':(.68,.25,.049),'Lacquer':(.085,.113,.11),'Rubber':(.016,.02,.023),'Gunmetal':(.105,.14,.165),'Chrome':(.54,.6,.63),'Ochre':(.85,.265,.032),'Ink':(.88,.79,.59),'Switch':(.87,.074,.018),'Glass':(.065,.133,.145),'Led':(1.,.84,.47)}
M={}
for k,rgb in palette.items():
 m=bpy.data.materials.new(k);m.diffuse_color=(*rgb,1);M[k]=m
names=['Barrel','Plunger']+[n+'_'+s for s in ['R','L'] for n in ['wrist','forearm']+[f+'0'+str(i) for f in ['Index','Middle','Ring','Little','Thumb'] for i in [1,2,3]]]
parents=[-1,0]
for h in (2,19):
 parents.extend([h+1,-1])
 for i in range(5):parents.extend([h,h+2+i*3,h+3+i*3])
ad=bpy.data.armatures.new('NS_Hands');arm=bpy.data.objects.new('Armature',ad);sc.collection.objects.link(arm)
def active(o):
 bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=o;o.select_set(True)
active(arm);bpy.ops.object.mode_set(mode='EDIT');root=ad.edit_bones.new('Root');root.head=(0,0,0);root.tail=(0,1,0)
for i in [0,1,3,2,*range(4,19),20,19,*range(21,36)]:
 b=ad.edit_bones.new(names[i]);b.head=A[i];b.tail=A[i]+[0,1,0]
 b.parent=ad.edit_bones[names[parents[i]]] if parents[i]>=0 else root
bpy.ops.object.mode_set(mode='OBJECT')
def obj(k,v,f):
 m=bpy.data.meshes.new(k);m.from_pydata(v,[],f);m.update()
 o=bpy.data.objects.new(k,m);sc.collection.objects.link(o);return o
def bind(o,idx,mat,smooth=True):
 o.parent=arm
 if mat:o.data.materials.append(M[mat])
 if smooth:o.data.polygons.foreach_set('use_smooth',np.ones(len(o.data.polygons),bool))
 mod=o.modifiers.new('Tendon','ARMATURE');mod.object=arm
 if idx!=None:
  vg=o.vertex_groups.new(name=names[idx]);vg.add(list(range(len(o.data.vertices))),1.,'REPLACE')
 if not o.data.uv_layers:
  uv=o.data.uv_layers.new()
  for l in o.data.loops:
   v=o.data.vertices[l.vertex_index].co
   uv.data[l.index].uv=((v.x+v.z*.381)*.1,(v.y+v.z*.74)*.1)
 return o
faces=json.loads((D/'faces.json').read_text())
def unit(v):return v/np.linalg.norm(v)
g=W.argmax(1)
def hand(sd,idx):
 v=V*[sd,1,1];basefaces=[f for f in faces if min(v[i,1] for i in f)>-8.45]
 o=obj('Anatomy_'+str(idx),v,basefaces if sd>0 else [f[::-1] for f in basefaces])
 # merge triangulation for smooth subdivision
 active(o);bm=bmesh.new();bm.from_mesh(o.data)
 bmesh.ops.join_triangles(bm,faces=list(bm.faces),angle_face_threshold=.58,angle_shape_threshold=.68)
 bm.to_mesh(o.data);bm.free()
 for j in range(17):
  vg=o.vertex_groups.new(name=names[j+idx])
  for k in np.where(W[:,j]>.0005)[0]:vg.add([int(k)],float(W[k,j]),'REPLACE')
 o.data.materials.append(M['Skin'])
 # Color channels for nail keratin, blood-rich pads, mid-phalange creases
 col=np.zeros((len(V),4),'f');col[:,3]=1.
 col[:,1]=np.clip((V[:,1]+1)/14,0,1)*.45
 for i in range(5):
  a=unit(dirs[i,2]);top=unit(np.cross(a,[0,0,1])) if i<4 else unit(np.cross([1,0,0],a))
  h=(V-J[i,2])@a;b=(V-J[i,2])@top;w=(V-J[i,2])@np.cross(a,top)
  isd=(g>=2+3*i)&(g<=4+3*i)
  nail=(b>.19)&(h>(.61 if i!=3 else .49))&(abs(w)<(.59 if i==4 else (.405 if i==3 else .47)))&isd
  # Rounded keratin edge
  size=1.16 if i==4 else (.77 if i==3 else 1.)
  edge=(abs(w)/(.49*size))**3.4+(abs((h-size*1.18)/(.65*size)))**3.2
  col[:,0]=np.maximum(col[:,0],np.clip((1.2-edge)*2,0,1)*np.clip((b-.14)*5.,0.,1.)*isd)
  print('nail',i,nail.sum())
  col[isd,1]=np.clip(.49+.26*h[isd]/1.9,.18,1)
  for j in range(3):
   dst=np.linalg.norm(V-J[i,j],axis=1)
   col[:,2]=np.maximum(col[:,2],np.exp(-dst**2*.64))
   crease=np.abs((V-J[i,j])@unit(dirs[i,j]))
   col[isd,1]=np.maximum(col[isd,1],np.exp(-crease[isd]**2*20-dst[isd]**2*.28))
 colors=o.data.color_attributes.new(name='Blood',type='BYTE_COLOR',domain='CORNER')
 it=np.array([l.vertex_index for l in o.data.loops])
 colors.data.foreach_set('color',col[it].ravel())
 m=o.modifiers.new('Detail','SUBSURF');m.levels=1;m.render_levels=1;bpy.ops.object.modifier_apply(modifier=m.name)
 bind(o,None,None)
 if sd==1:
  vv=np.array([list(a.co) for a in o.data.vertices]);ww=np.zeros((len(vv),17))
  for a in o.data.vertices:
   for gg in a.groups:ww[a.index,gg.group]=gg.weight
  np.savez(D/'fine.npz',v=vv,w=ww)
 # anatomical color response follows the surface through the animation
 uv=o.data.uv_layers.new(name='Folds')
 for l in o.data.loops:
  a=o.data.vertices[l.vertex_index].co
  uv.data[l.index].uv=(a.z*.1,(sd*a.x)*.1)
 
 print('NEW',len(o.data.vertices),len(o.data.polygons))
 return o
def ring(mat,rows,idx=0,count=88,offset=(0,0,0),ori=None,fn=None):
 v=[];f=[];col=[]
 for i,(z,r) in enumerate(rows):
  for j in range(count):
   u=j*2*pi/count
   p=np.array([cos(u)*r,sin(u)*r,z]) if fn==None else np.array(fn(u,r,z,i))
   v.append((ori@p if ori is not None else p)+offset)
   if i:
    a=(i-1)*count+j;b=(i-1)*count+(j+1)%count
    f.append((a,b,b+count,a+count))
 o=obj(mat+str(idx),v,f)
 return bind(o,idx,mat)
def barrel(mat,r,lo,hi,b=.045,idx=0,at=(0,0,0),ori=None):
 b=min(b,(hi-lo)*.36,r*.15)
 return ring(mat,[(lo,.003),(lo,r-b),(lo+b*.28,r-b*.22),(lo+b,r),(hi-b,r),(hi-b*.28,r-b*.22),(hi,r-b),(hi,.003)],idx,88,at,ori)
for sd,idx in [(1,2),(-1,19)]:
 hand(sd,idx)
 # Textile ribbing and folded jacket with stitched seam 
 def rib(u,r,z,i):
  k=r+.047*math.cos(64*u)
  return [k*cos(u),-z,k*1.08*sin(u)-.17*z]
 ring('Rib',[(3.34,1.94),(3.34,2.46),(3.42,2.56),(3.5,2.6),(3.7,2.62),(6.45,3.04),(6.68,3.13),(7.3,3.2)],idx+1,256,fn=rib)
 for j in [0,.33]:
  ring('Copper' if j==0 else 'Storm',[(4.36+j,2.74+.15*j),(4.39+j,2.78+.15*j),(4.51+j,2.8+.15*j),(4.54+j,2.74+.15*j)],idx+1,256,fn=rib)
 def cloth(u,r,z,i):
  ph=u*sd
  k=r+.20*cos(3*ph+z*.6)+.11*sin(7*ph+.34*z)+.11*sin(11*ph+z*.2)
  return [k*cos(u),-z-(.4*cos(2*ph+.25*z)+.62*sin(ph+1.35))*(.18 if z<7 else min(1.,(z-6)/5)),k*sin(u)-1.25]
 ring('Storm',[(6.18,2.9),(6.19,3.28),(6.27,3.5),(6.5,3.58),(6.6,3.56),(6.64,3.52),(6.7,3.5),(6.8,3.6),(7.2,3.69),(7.64,3.68),(8.2,3.45),(8.47,3.53),(8.98,4.09),(9.67,4.37),(10.4,4.32),(11.7,4.15),(12.1,4.17),(12.32,4.01),(12.52,4.03),(12.83,4.26),(13.6,4.59),(15.5,4.92),(16.9,4.66),(17.4,4.73),(18.3,5.2),(19.,5.25),(20.9,5.),(21.4,4.95),(23.7,5.5),(29.,5.41),(36.,5.1),(42.,4.9)],idx+1,96,fn=cloth)
# Hard anodised barrel and fluted lamp head. Units = cm
barrel('Lacquer',1.92,-16.36,7.96)
barrel('Rubber',1.961,-14.32,3.8)
for j in range(3):
 barrel('Gunmetal',2.015,-16.36+j*.38,-16.04+j*.38)
barrel('Rubber',2.01,-16.4,-16.28)
barrel('Copper',2.01,-15.18,-14.87)
barrel('Gunmetal',1.99,-14.83,-14.38)
for q in [-7,-6.79,-6.56,-6.3,3.52,3.78]:
 barrel('Lacquer',1.99,q,q+.115)
for q in [4.0,7.3]:barrel('Copper',1.965,q,q+.10)
barrel('Gunmetal',1.947,4.12,7.25)
barrel('Gunmetal',2.09,7.45,8.25)
ring('Gunmetal',[(8.18,2.02),(8.26,2.18),(9.36,3.13),(9.48,3.2),(12.9,3.2),(12.93,3.0),(12.86,2.93),(11.9,2.9)])
for j in range(6):
 h=8.24+j*.32;barrel('Lacquer' if j%2 else 'Gunmetal',min(3.38,2.48+j*.26),h,h+.185)
barrel('Copper',3.253,10.14,10.51)
barrel('Rubber',3.235,10.60,11.70)
barrel('Chrome',3.235,11.8,11.94)
ring('Gunmetal',[(11.98,3.15),(12.05,3.37),(12.16,3.4),(13.38,3.4),(13.45,3.33),(13.46,3.06),(13.43,3.),(12.18,2.99)])
ring('Chrome',[(12.04,.18),(12.10,1.47),(12.91,2.88),(12.98,2.96)])
barrel('Glass',2.89,12.99,13.014)
barrel('Led',.67,13.02,13.07)
# Switch travel is separate from grip.
orient=np.array([[-n[1],n[0],0],[0,0,1],n]).T
barrel('Rubber',.982,-.31,.08,.06,0,B-[*C,0],orient)
barrel('Copper',.864,.075,.145,.05,0,B-[*C,0],orient)
barrel('Switch',.688,-.21,.035,.09,1,(0,0,0),orient)
for j in range(8):
 q=2*pi*j/8
 barrel('Gunmetal',.052,.026,.049,.007,1,orient@np.array([.43*cos(q),.43*sin(q),0]),orient)
def typeface(msg,size,at,ori,ink,idx=0):
 m=bpy.data.curves.new(msg,'FONT');m.body=msg;m.size=size;m.align_x='CENTER';m.align_y='CENTER';m.extrude=.006;m.resolution_u=4
 o=bpy.data.objects.new(msg,m);sc.collection.objects.link(o)
 active(o);bpy.ops.object.convert(target='MESH')
 o.data.transform(Matrix.Translation(Vector(at))@Matrix(ori).to_4x4());bind(o,idx,ink,False)
for j,ch in enumerate('N O R T H   /   0 7'):
 if ch==' ':continue
 ang=-pi*.68+(j-9)*.063
 typeface(ch,.39,[3.25*cos(ang),3.25*sin(ang),11.14],[[-sin(ang),0,cos(ang)],[cos(ang),0,sin(ang)],[0,1,0]],'Ink')
mesh=[o for o in sc.objects if o.type=='MESH'];active(mesh[0])
for o in mesh:o.select_set(True)
bpy.ops.object.join()
m=bpy.context.object;m.name='FieldKit'
print('GEO',len(m.data.vertices),len(m.data.polygons),[k.name for k in m.data.materials])
(D/'mats.json').write_text(json.dumps([k.name for k in m.data.materials]))
(D/'bones.json').write_text(json.dumps(names))
active(arm);m.select_set(True)
opts=dict(use_selection=True,use_armature_deform_only=False,add_leaf_bones=False,axis_forward='-Z',axis_up='Y',use_custom_props=False,path_mode='STRIP')
bpy.ops.export_scene.fbx(filepath=str(D/'SK_Prism.fbx'),object_types={'ARMATURE','MESH'},bake_anim=False,mesh_smooth_type='FACE',colors_type='LINEAR',**opts)
active(arm)
history={}
for j,na in enumerate(names):
 b=arm.pose.bones[na];b.rotation_mode='QUATERNION'
 pa=parents[j]
 q=Q[:,j] if pa<0 else Q[:,pa].transpose(0,2,1)@Q[:,j]
 loc=P[:,j]-A[j] if pa<0 else (Q[:,pa].transpose(0,2,1)@(P[:,j]-P[:,pa])[:,:,None])[:,:,0]-A[j]+A[pa]
 for f,row in enumerate(q):
  qt=Matrix(row).to_quaternion()
  if na in history and history[na].dot(qt)<0:qt.negate()
  history[na]=qt;b.rotation_quaternion=qt;b.keyframe_insert('rotation_quaternion',frame=f+1,group=na)
  if j<2 or j in (3,20) or f==0:b.location=loc[f];b.keyframe_insert('location',frame=f+1,group=na)
arm.animation_data.action.name='NightWatch'
sc.frame_set(176)
bpy.ops.wm.save_as_mainfile(filepath=str(D/'NightShift.blend'))
bpy.ops.export_scene.fbx(filepath=str(D/'AN_Prism.fbx'),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.,**opts)
print('BUILT')


