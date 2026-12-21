import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from letter import *
from mathutils.bvhtree import BVHTree
a=dict(np.load(D/'cal.npz'))
bad=[];track=[]
for i in range(181):
 x=models(a,i);p,f=seams(x)
 sheets=[BVHTree.FromPolygons(v.tolist(),ff.tolist(),all_triangles=True) for v,(_,ff) in zip(x,parts)]
 side=BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
 r=[len(sheets[0].overlap(sheets[1])),len(sheets[0].overlap(sheets[2])),len(sheets[1].overlap(sheets[2])),len(side.overlap(sheets[2]))]
 g=min(v[:,2].min() for v in x)
 if sum(r) or g<0:bad.append([i,*r,round(g*10,2)])
 track.append([i,*r,g*10])
print('paper',len(bad),'bad',bad[:12],bad[-5:],flush=True)
np.savetxt(D/'papercheck.csv',track,delimiter=',',header='frame,back_front,back_note,front_note,edge_note,lowest_z_mm',comments='',fmt='%.5f')