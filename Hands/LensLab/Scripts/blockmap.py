"""Geometry-only raycast. Object blocks the ray if a triangle lies at least 2 mm before a joint marker."""
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np,struct
L=Path(__file__).resolve().parents[1];Q=L/'QA'
for k in ('Rifle','Pistol'):
 with (Q/(k+'-intersect.bin')).open('rb')as f:
  nv,nf=struct.unpack('<II',f.read(8))
  v=np.fromfile(f,'<f4',3*nv).reshape(-1,3);t=np.fromfile(f,'<i4',3*nf).reshape(-1,3)
 tree=BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
 rs=np.load(Q/(k+'-rays.npz'));origin=rs['origin'];x=rs['target']
 distance=np.full(x.shape[:-1],np.nan)
 for i in range(len(x)):
  o=Vector(origin[i])
  for h in [0,1]:
   for point,p in enumerate(x[i,h]):
    d=Vector(p)-o
    found=tree.ray_cast(o,d.normalized(),d.length+2)
    if found[-1] is not None:distance[i,h,point]=(d.length-found[-1])*10.
 masked=distance>2
 print('OCCLUDED',k,'tips',masked[:,:,4::4].sum((0,2)),'any hand',masked.any(axis=2).sum(0))
 np.savez_compressed(Q/(k+'-items.npz'),blocked=masked,hitBeforeMm=distance)
