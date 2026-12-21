import bpy,bmesh,numpy as np,math,json,random
from math import sin,cos,pi
from mathutils import Vector,Matrix
from pathlib import Path
L=Path('C:/FlowLab/Hands');D=L/'Build'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
groups={};items=[]
def group(m,b):
 if (m,b) not in groups:groups[m,b]=bmesh.new()
 return groups[m,b]
G=Matrix.Identity(4)
def T(x,y,z):return Matrix.Translation((x,y,z))
def Z(a):return Matrix.Rotation(a,4,'Z')
def X(a):return Matrix.Rotation(a,4,'X')
def box(m,x,y,z,w,d,h,b=.06,a=0):
 bm=group(m,min(b,min(w,d,h)*.26))
 bmesh.ops.create_cube(bm,size=1,matrix=G@T(x,y,z)@Z(a)@Matrix.Diagonal((w,d,h,1)))
def cyl(m,x,y,z,r,h,axis='Z',b=.05,s=32):
 bm=group(m,min(b,min(r,h)*.3))
 ori=Matrix.Identity(4) if axis=='Z' else X(pi/2) if axis=='Y' else Matrix.Rotation(pi/2,4,'Y')
 bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=s,radius1=r,radius2=r,depth=h,matrix=G@T(x,y,z)@ori)
def text(m,t,x,y,z,h,up=True):
 f=bpy.data.curves.new('Type','FONT');f.body=t;f.align_x='CENTER';f.align_y='CENTER';f.size=h;f.extrude=.005;f.resolution_u=4
 ob=bpy.data.objects.new('Type',f);sc.collection.objects.link(ob)
 ob.matrix_world=G@T(x,y,z)@(X(pi/2) if up else X(0))
 ob.data.materials.append(mat(m));items.append(ob)
def mat(m):return bpy.data.materials.get(m) or bpy.data.materials.new(m)
def wire(m,pts,r=.09,sides=6):
 f=bpy.data.curves.new('Lead','CURVE');f.dimensions='3D';f.bevel_depth=r;f.bevel_resolution=1
 sp=f.splines.new('POLY');sp.points.add(len(pts)-1)
 for a,p in zip(sp.points,pts):a.co=(*p,1)
 o=bpy.data.objects.new('Lead',f);sc.collection.objects.link(o);o.matrix_world=G.copy();o.data.materials.append(mat(m));items.append(o)
# timber work bench, brass alignment screws
box('Oak',0,15,-2.45,176,76,4.9,.34)
for j in range(7):
 y=-18+j*10.7
 box('Black',0,y,.004,175,.045,.009,0)
 for x in [-37,37]:
  cyl('Copper',x,y+.52,.009,.24,.02,b=0,s=14)
  box('Black',x,y+.52,.022,.37,.043,.012,0,.4)
# survey contour map folded over an older carbon copy
G=T(-26,3,.028)@Z(.219)
box('Green',0,0,.09,29,35,.15,.055)
box('Black',0,0,.216,28,34,.12,.04)
box('Paper',.22,.15,.322,27.1,33,.1,.026,-.04)
box('Paper',0,0,.415,26.8,32.5,.093,.021)
for j in range(11):
 box('Blue',-12+j*2.4,0,.468,.025,25,.008,0)
 box('Blue',0,-12.5+j*2.5,.468,24,.025,.008,0)
for w in [-1,1]:
 box('Blue',12.16*w,0,.47,.085,25.3,.012,0)
 box('Blue',0,12.65*w,.47,24.37,.085,.012,0)
rng=random.Random(214)
for cx,cy,rad in [(-7,6,4.),(3.84,-5.38,4.7),(5.5,6.75,4.5),(-7.3,-7,3.48),(-1,1,2.5),(-6,-.2,2.12)]:
 for i in range(8):
  points=[]
  for j in range(73):
   k=2*pi*j/72;w=(i+1)/8
   a=rad*w*(1+.17*cos(k*3+.2*i)+.061*sin(7*k+.45*w)+.052*sin(9*k+cx))
   points.append((cx+cos(k)*a,cy+sin(k)*a*.83,.478))
  wire('Green',points,.017)
wire('Red',[(-10,-11,.49),(-6,-8,.49),(-6.2,-5,.49),(-1,2,.49),(2,1,.49),(7,7,.49)],.067)
for x,y in [(-10,-11),(-1,2),(7,7)]:
 wire('Red',[(x+.65*cos(i*.2*pi),y+.65*sin(i*.2*pi),.512) for i in range(11)],.08)
text('Blue','ALPINE   SURVEY    /    07',-1.4,14.19,.486,1.36,False)
text('Red','N',10.68,14.2,.489,1.24,False)
text('Green','WEST  RIDGE      /      1 : 24 000',0,-14.32,.487,.76,False)
# graphite pencil
G=G@T(-6,-2,.92)@Z(-.28)
cyl('Copper',0,0,0,.424,15,'Y',.01,6);cyl('Chrome',0,-7.45,0,.433,1.04,'Y');cyl('Red',0,-8.24,0,.404,.59,'Y')
# portable receiver
G=T(-20.4,31,.04)@Z(-.165)
for i in [-9,9]:box('Black',i,0,.5,2,8,1,.28)
box('Green',0,0,8.48,26,11.4,15.6,1.42)
box('Gunmetal',0,-5.73,8.35,24.7,.51,14.3,.2)
box('Black',0,-6,8.4,24.1,.18,13.7,.05)
for i in range(31):box('Lacquer',-11.32+i*.385,-6.17,8.73,.231,.32,11.87,.08)
box('Green',5.99,-6.15,8.6,11.3,.38,12.65,.14)
box('Chrome',6,-6.42,11.6,10.05,.26,4.16,.1)
box('Black',6,-6.58,11.6,9.7,.13,3.8,.06)
box('Mint',6,-6.68,11.55,8.98,.075,3.04,.02)
text('Black','107.  8',5.7,-6.75,11.57,2.36)
for i in range(27):box('Green',1.88+i*.315,-6.74,12.82,.04,.03,.43 if i%5==0 else .21,0)
for i in range(4):
 x=1.8+i*2.74;cyl('Black',x,-6.82,6.66,1.19,1.23,'Y')
 cyl('Copper' if i==3 else 'Gunmetal',x,-7.5,6.66,1.02,.31,'Y')
 box('Ivory',x,-7.67,7.24,.12,.06,.72,.012)
text('Ivory','F M     /     S T A T I O N',5.95,-6.39,3.54,.64)
for i in [-8,8]:box('Black',i,0,17.37,1.1,1.44,3.7,.29)
box('Lacquer',0,0,19,17.04,1.64,1.24,.34)
for i in [-11,11]:
 for j in [2,14.87]:cyl('Chrome',i,-6.35,j,.19,.13,'Y',.025,12)
cyl('Chrome',-10.3,3.3,27,.16,26)
cyl('Black',-10.3,3.3,40,.28,.65)
# task light with wire cage
G=T(24.5,22,0)
for h,r,m,th in [(.41,6,'Black',.82),(1.13,5.95,'Blue',.88),(1.84,5.53,'Copper',.6),(2.65,5.24,'Green',1.24),(3.84,4.02,'Gunmetal',1.4),(4.8,3.39,'Black',.61),(12.1,1.81,'Tungsten',13.8),(19.54,4.85,'Green',1.3),(20.44,4.88,'Copper',.39),(21.31,3.84,'Green',1.38),(22.36,2.92,'Black',.87),(23.16,2.34,'Copper',.78)]:
 cyl(m,0,0,h,r,th,b=.2,s=48)
for j in range(12):
 a=j*pi/6;wire('Lacquer',[(cos(a)*r,sin(a)*r,h) for h,r in [(4.1,3.7),(5.6,4.25),(18,4.25),(19,3.94)]],.155)
for a in [5.62,9.17,15.68,18.14]:
 wire('Copper',[(4.3*cos(i*pi/30),4.3*sin(i*pi/30),a) for i in range(61)],.12)
wire('Black',[(-3.8,0,21),(-4,0,24),(-2.7,0,26.5),(2.7,0,26.5),(4,0,24),(3.8,0,21)],.27)
# notebook and steel key
G=T(30,-7,.07)@Z(-.29)
box('Red',0,0,.65,21,23,1.26,.3);box('Paper',0,0,1.35,20.3,22.65,1.1,.08);box('Red',0,0,1.97,21,23,.24,.08)
box('Black',7.6,0,2.14,.81,23.1,.09,.04)
text('Ink','NIGHT LOG',-1,4,2.11,1.89,False);text('Ink','07   /   19',-1,1.8,2.12,.88,False)
G=T(0,0,0)
# steel lift door, conduit runs and weathered wall
box('Patina',0,155,40,620,12,390,.12)
box('Oak',0,0,-94,700,520,8,.02)
box('Patina',0,0,178,700,530,10,.07)
for i in (-1,1):
 box('Patina',i*175,0,30,15,340,330,.12)
 box('Gunmetal',i*58,142,20,8,13,229,.76)
 box('Black',i*53.7,139,20,1.32,14,226,.51)
 box('Blue',i*26.58,145,19,52.9,12,219,.71)
 for h in [-58,-30,3,104,123]:
  box('Lacquer',i*26.58,138.47,h,50,.86,1.03,.12)
  for k in [5,47]:cyl('Chrome',i*k,137.84,h,.45,.5,'Y',.04,12)
 for j in range(4):
  x=i*(86+j*7.2);cyl('Copper' if j==0 else 'Gunmetal',x,139,33,2.44,265,b=.4)
  for a in [0,64,121]:cyl('Lacquer',x,139,a,3.1,4.2,b=.3)
 for j in range(7):
  box('Black',i*26.58,138.3,80+2.97*j,37,1.44,1.63,.42)
 box('Glass',i*121,145,65,40,6,93)
 for j in range(12):box('Frost',i*121,141,27+6.9*j,36,3,2.43)
 for j in range(5):box('Black',i*(104+8*j),137,66,1.5,2,90,.1)
 box('Copper',i*26.6,138.68,21,52.5,.55,2.25,.05)
 box('Green',i*26.6,138.64,13.6,52.5,.56,10.3,.05)
box('Lacquer',0,140,134,125,14,9,.6)
box('Black',0,132,134,54,4,6,.7)
box('Frost',0,129,134,49,2,3,.3)
text('Ivory','0',-14,138.65,52,49)
text('Ivory','7',14,138.65,52,49)
text('Ink','N O R T H',-25,138.1,14,5.7);text('Ink','R I D G E',25,138.1,14,5.7)
box('Black',-67,140,41,10,13,26,1);box('Gunmetal',-67,133,41,9.5,2,24,.68)
box('Ruby',-67,131.5,48,5.9,1,2,.3)
for i in range(3):
 for j in range(4):box('Black',-69+i*2,131.48,43-j*2.7,1.65,1.3,1.87,.3)
# convert curves together, then consolidate by surface
bpy.ops.object.select_all(action='SELECT');bpy.context.view_layer.objects.active=items[0];bpy.ops.object.convert(target='MESH')
for (m,b),bm in groups.items():
 if b>.001:bmesh.ops.bevel(bm,geom=list(bm.edges),offset=b,segments=3,affect='EDGES',profile=.5)
 mesh=bpy.data.meshes.new(m);bm.to_mesh(mesh);bm.free();mesh.update()
 o=bpy.data.objects.new(m,mesh);sc.collection.objects.link(o)
 mesh.materials.append(mat(m));uv=mesh.uv_layers.new()
 for f in mesh.polygons:
  n=f.normal
  for i in f.loop_indices:
   v=mesh.vertices[mesh.loops[i].vertex_index].co
   if m=='Oak':uv.data[i].uv=(.5+v.x/120,.55+v.y/120+v.z/160)
   elif m=='Patina':uv.data[i].uv=((v.x+v.y)/220,(v.z+v.y)/220)
   else:uv.data[i].uv=((v.x+.35*v.z)*.1,(v.y+v.z*.76)*.1)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.join();o=bpy.context.object;o.name='Lookout'
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
print('ROOM',o.dimensions,len(o.data.vertices),[m.name for m in o.data.materials])
bpy.ops.wm.save_as_mainfile(filepath=str(D/'Lookout.blend'))
bpy.ops.export_scene.fbx(filepath=str(D/'SM_Lookout.fbx'),object_types={'MESH'},bake_anim=False,axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',path_mode='STRIP')

