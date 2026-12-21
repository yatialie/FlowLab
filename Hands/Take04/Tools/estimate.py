import csv,json,sys,numpy as np
from pathlib import Path
from scipy.spatial.distance import pdist
from stability import samples,patches
L=Path(__file__).resolve().parents[1];D=L/'Build'
out=Path(sys.argv[1]);lab=sys.argv[2];anim=sys.argv[3]
from surface_lib import g,ns
target=out/'Checks';target.mkdir(exist_ok=True)
ref=dict(np.load(D/(anim+'.npz')))
runtime=dict(np.load(D/('runtime_'+lab+'.npz')))
faces=np.genfromtxt(L/'Review'/('runtime_'+lab+'-touch.csv'),names=True,dtype=None,encoding='utf8',delimiter=',')
tr=np.genfromtxt(L/'Review'/(lab+'-Player-bones.csv'),names=True,delimiter=',')
assert len(tr)==180
events=[]
for h,k,f1,f2,ix in patches:
 side='RL'[h];digit='IMRPT'[k]
 r=faces[(faces['frame']>=f1-422)&(faces['frame']<=f2-422)&(faces['hand']==side)&(faces['finger']==digit)]
 ids=np.flatnonzero((g==4+k*3)&(np.arange(len(g))<ns))
 uv,sep=samples(runtime,h,ids,f1,f2)
 idx=list(ids).index(ix)
 dr=pdist(uv[:,idx,:2]).max()
 weights=np.exp(-((sep-sep.min(1)[:,None])/.39)**2)
 centroid=(uv[:,:,:2]*weights[...,None]).sum(1)/weights.sum(1)[:,None]
 events.append([side,digit,f1,f2,ix,*[round(float(v),4) for v in [np.percentile(r['mm'],95),np.percentile(sep[:,idx],95),dr,pdist(centroid).max(),pdist(np.stack([r['u_mm'],r['v_mm']],1)).max()]]])
with (target/'Grips.csv').open('w',newline='') as file:
 w=csv.writer(file)
 w.writerow(['hand','digit','source_first','source_last','vertex','patch_min_gap_p95_mm','marker_approx_gap_p95_mm','marker_travel_mm','patch_centroid_travel_mm','nearest_vertex_travel_mm'])
 w.writerows(events)
print('HAND FINGER start end marker gapP95 approx_P95 drift center nearest')
for r in events:print(*r)
print('maxima',np.max([r[5:] for r in events],0))
stats={key:float(tr[key].max()) for key in tr.dtype.names[1:]}
stats['hand_patch_p95_max_mm']=max(r[5] for r in events)
stats['marker_approx_p95_max_mm']=max(r[6] for r in events)
stats['marker_travel_max_mm']=max(r[7] for r in events)
stats['centroid_travel_max_mm']=max(r[8] for r in events)
stats['different_vertex_travel_max_mm']=max(r[9] for r in events)
stats['estimated_projection_error_px']=dict(zip(['median','p90','p95','max'],map(float,np.percentile(ref['err'][:180],[50,90,95,100]))))
rig=np.genfromtxt(L/'Review'/(lab+'-blender.csv'),names=True,delimiter=',')
stats['blender_count']=len(rig)
stats['blender_hits']={key:int((rig[key]>0).sum()) for key in rig.dtype.names[1:-1]}
stats['blender_min_desk_mm']=float(rig['low_point_mm'].min())
stats['runtime_issues']=len((L/'Review'/('runtime_'+lab+'-issues.csv')).read_text().splitlines())-1
stats['free_above_2mm_frames']=[i for i in range(180) if rig[2*i]['low_point_mm']>2. and faces['mm'].reshape(180,10)[i].min()>2.]
print('GEOMETRY',stats)
(target/'Result.json').write_text(json.dumps(stats,indent=2))
