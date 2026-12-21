import bpy,numpy as np,math
from pathlib import Path
L=Path('C:/FlowLab/Hands/Take03')
bpy.ops.wm.open_mainfile(filepath=str(L/'Build/NightShift.blend'))
o=next(o for o in bpy.context.scene.objects if o.type=='MESH')
q=np.load(L/'Build/motion.npz')
for i,s in [(3,'R'),(20,'L')]:
 v=np.array([a.co[:] for a in o.data.vertices if o.vertex_groups[max(a.groups,key=lambda g:g.weight).group].name=='forearm_'+s])
 floor=[];mapp=[]
 for f in range(721):
  u=v@q['Q'][f,i].T+q['P'][f,i];x,y,z=u.T
  floor.append(np.min(z[y>=-23],initial=50))
  dx=(x+26)*.976+(y-3)*.217;dy=-(x+26)*.217+(y-3)*.976
  mapp.append(np.min(z[(abs(dx)<14.6)&(abs(dy)<17.55)],initial=50)-.52)
 print(s,len(v),min(floor)*10,np.argmin(floor),min(mapp)*10,np.argmin(mapp))

