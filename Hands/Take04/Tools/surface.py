import numpy as np,sys,math,bpy,bmesh,json
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from pathlib import Path
L=Path(__file__).resolve().parents[1];D=L/'Build'
d=dict(np.load(D/'cal.npz'));V,W,J,E=map(d.get,('V','W','J','E'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def active(o):
 bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=o;o.select_set(True)
def ob(name,v,f):
 m=bpy.data.meshes.new(name);m.from_pydata(v,[],f);m.update()
 o=bpy.data.objects.new(name,m);sc.collection.objects.link(o);return o
def unit(a):return a/np.linalg.norm(a,axis=-1,keepdims=True).clip(1e-7)
f=json.loads((D/'faces.json').read_text())
o=ob('Neutral',V,[g for g in f if min(V[x,1] for x in g)>-7.3])
active(o);bm=bmesh.new();bm.from_mesh(o.data)
bmesh.ops.join_triangles(bm,faces=list(bm.faces),angle_face_threshold=.59,angle_shape_threshold=.715)
bm.to_mesh(o.data);bm.free()
for j in range(17):
 vg=o.vertex_groups.new(name='B'+str(j))
 for k in np.where(W[:,j]>.0005)[0]:vg.add([int(k)],float(W[k,j]),'REPLACE')
m=o.modifiers.new('Skin','SUBSURF');m.levels=1;m.render_levels=1;bpy.ops.object.modifier_apply(modifier=m.name)
# Keep only connected surface.
bm=bmesh.new();bm.from_mesh(o.data)
bmesh.ops.delete(bm,geom=[a for a in bm.verts if not a.link_faces],context='VERTS')
bm.to_mesh(o.data);bm.free()
v=np.array([list(a.co) for a in o.data.vertices]);w=np.zeros((len(v),17))
for a in o.data.vertices:
 for g in a.groups:w[a.index,g.group]=g.weight
w/=np.sum(w,axis=1)[:,None].clip(1.e-6)
faces=[list(f.vertices) for f in o.data.polygons]
label=w.argmax(1)
print('basis',v.shape,len(faces),np.percentile(w.sum(1),[0,100]))
# Soft tissue bands and convex nail plates fitted in the distal phalanx frame.
nails=[];nfaces=[];nmeta=[];nwt=[];uvn=[];B=[]
skinColor=np.zeros((len(v),4));skinColor[:,3]=1.
skinColor[:,0]=.14*np.clip(v[:,1]/8,0,1)
skinColor[:,2]=np.clip(.23-.7*v[:,0],0,1)*np.clip(v[:,1]/4.1,0,1)
uvs=np.empty((len(v),2));uvs[:]=np.stack([v[:,2],v[:,1]],1)
for k in range(5):
 a=unit(E[k,2]);b=unit(np.cross(a,[0,0,1])) if k<4 else unit(np.cross([1,0,0],a))
 w0=unit(np.cross(b,a))
 m=(label>=2+3*k)&(label<5+3*k)
 idx=np.where(m)[0]
 mm=(label==4+3*k)
 top=[1.96,1.86,1.735,1.79,2.47][k];low=[.65,.54,.503,.655,.868][k]
 wide=[.47,.486,.443,.373,.586][k]
 local=(v-J[k,2])@np.stack([w0,a,b],axis=1)
 # map the curved skin along each digit for the normal/crease response
 print(k,'nail range',local[mm].min(0).round(3),local[mm].max(0).round(3))
 bvh=BVHTree.FromPolygons(v.tolist(),[face for face in faces if m[face[0]]])
 def cast(xx,yy):
  ray=J[k,2]+xx*w0+yy*a+2.35*b
  pt=bvh.ray_cast(Vector(ray),Vector(-b),5.)[0]
  return float((np.array(pt)-J[k,2])@b) if pt is not None else np.nan
 print('ridge',[(round(float(y),2),np.round([cast(t,y) for t in [-wide,0,wide]],2).tolist()) for y in np.linspace(low,top,5)])
 B.append([a,b,w0])
 # Slightly asymmetric keratin nail, rounded proximal folds and a thin free edge.
 cols=19;rows=27;start=len(nails)
 for j in range(rows):
  t=j/(rows-1)
  for r in range(cols):
   l=r/(cols-1)*2-1;u=abs(l)
   yy=low+.04+(top+.172-low-.04)*t+(.216*(1-t)-.19*t)*u**3
   center=[-.052,-.055,-.012,.031,.02][k]*t
   xx=wide*l*(.83+.145*np.sin(2.7*t)+.04*t)+center
   hx=cast(xx,yy)
   zc=cast(center,min(yy,top-.18))
   near=cast(center,min(yy,top-.125))
   hcap=.032+.005*math.sin(2*t)
   surf=zc-hcap*.16-(.142 if k==4 else .132)*l*l-.03*l
   if np.isfinite(hx):surf=surf*.57+hx*.43 if t<.77 else max(surf,hx)
   surf+=.040-.036*(1-t)**10-.024*u**8-.056*t**8
   if t<.77 and np.isfinite(hx):surf=max(hx+.015-.022*u**7,surf)
   if not np.isfinite(surf):raise ValueError((k,xx,yy,zc,hx))
   pt=J[k,2]+a*yy+xx*w0+surf*b
   wt=np.zeros(17);wt[4+3*k]=1.
   free=np.clip((t+.061*l*l-.807)*17,0,1)
   half=np.clip((.185-t-.148*l*l)*18,0,1)
   nails.append(pt);nwt.append(wt);nmeta.append([free,half,.5*np.clip(u**5+(1-t)**13,0,1),1]);uvn.append([l*.5+.5,t])
   if j and r:
    n=len(nails)-1
    nfaces.append([n-cols-1,n-1,n,n-cols])
 edge=[*range(cols),*[j*cols+cols-1 for j in range(1,rows)],*range(rows*cols-2,(rows-1)*cols-1,-1),*[j*cols for j in range(rows-2,0,-1)]]
 edge=[start+j for j in edge];lower=[]
 for ii in edge:
  lower.append(len(nails));nails.append(nails[ii]-b*(.055+.055*(1.-nmeta[ii][0]))-.022*a*nmeta[ii][0])
  nwt.append(nwt[ii]);nmeta.append(nmeta[ii]);uvn.append(uvn[ii])
 for j in range(len(edge)):nfaces.append([edge[j-1],edge[j],lower[j],lower[j-1]])
 # Rounded fingertip coloration and cuticle rim

 h,r,c=local.T
 skinColor[mm,0]=np.maximum(skinColor[mm,0],np.clip((r[mm]-.16)/1.8,0,1)*.5+.29)
 skinColor[mm,2]=np.clip(.5-1.46*c[mm],.06,1.)
 for j in range(3):
  base=J[k,j];seg=unit(E[k,j]);s0=unit(np.cross(seg,[0,0,1])) if k<4 else unit(np.cross([1,0,0],seg))
  along=(v-base)@seg
  dif=v-base;rad=np.linalg.norm(dif,axis=1)
  active=np.exp(-(rad/1.52)**2)
  folds=np.exp(-((along+.083)/.1)**2)+.3*np.exp(-((along-.176)/.13)**2)
  skinColor[:,1]=np.maximum(skinColor[:,1],np.clip((folds*.93+.51)*active*(.38+.62*m),0,1))
  part=label==2+3*k+j
  if j==0:
   skinColor[:,0]=np.maximum(skinColor[:,0],active*.75)
  uvs[part,0]=((dif@unit(np.cross(s0,seg)))[part])+k*2.5
  uvs[part,1]=along[part]+np.sum(np.linalg.norm(E[k,:j],axis=1))
np.savez(D/'nails.npz',V=nails,W=nwt,col=nmeta,uv=uvn,faces=nfaces)
print("Nails",len(nails),len(nfaces))
np.savez(D/'fine.npz',V=v,W=w,B=B,col=skinColor,uv=uvs)
(D/'surface.json').write_text(json.dumps(faces))