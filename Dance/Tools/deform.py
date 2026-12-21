import bpy,numpy as np
from pathlib import Path
L=Path('C:/FlowLab/Dance')
bpy.ops.wm.open_mainfile(filepath=str(L/'Afterglow.blend'))
s=bpy.context.scene;B=bpy.data.objects['Root'].pose.bones
d=np.load(L/'RigData.npz');g=d['groups'].tolist()
skin=[];r=[]
for i in range(484):
 s.frame_set(i+1)
 skin.append([np.array(B[k].matrix@B[k].bone.matrix_local.inverted()) for k in g])
 r.append([np.array(B[k].matrix) for k in g])
normals=np.empty(len(d['verts'])*3,dtype='f')
bpy.data.objects['Aster'].data.vertices.foreach_get('normal',normals)
np.savez(L/'Review/kin.npz',skin=skin,mat=r,normals=normals.reshape(-1,3))

