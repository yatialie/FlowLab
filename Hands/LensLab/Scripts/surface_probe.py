"""Read installed template prop meshes temporarily for geometric occlusion checks in the QA sandbox."""
from pathlib import Path
import unreal as u,struct,array,json
L=Path(__file__).resolve().parents[1]
print('PROCEDURE',[f for f in dir(u)if 'ProceduralMesh' in f])
api=getattr(u,'ProceduralMeshLibrary',None)or getattr(u,'KismetProceduralMeshLibrary',None)
for k in ('Rifle','Pistol'):
 o=u.load_asset(f'/Game/Weapons/{k}/Meshes/SM_{k}')
 print('SECTION',k,o.get_num_sections(0),[f for f in dir(o) if 'description' in f])
 if not api:continue
 v=[];f=[]
 for sec in range(o.get_num_sections(0)):
  p,t,n,uv,tan=api.get_section_from_static_mesh(o,0,sec)
  f.extend([len(v)//3+i for i in t]);v.extend(q for point in p for q in [point.x,point.y,point.z])
 print('VISIBILITY',k,len(v)//3,len(f)//3)
 if v and f:
  with (L/'QA'/(k+'-intersect.bin')).open('wb')as b:
   b.write(struct.pack('<II',len(v)//3,len(f)//3))
   array.array('f',v).tofile(b);array.array('i',f).tofile(b)
