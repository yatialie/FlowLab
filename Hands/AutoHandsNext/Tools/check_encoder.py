from pathlib import Path
import numpy as np,json
R=Path(__file__).resolve().parents[1]
rows=[]
for k in range(3):
 name='P%03d.npz'%k
 a,b=[dict(np.load(R/'Train'/f/name)) for f in ('observations','equiv')]
 stats={q:float(np.nanmax(np.abs(a[q]-b[q]))) for q in ('score','fingers','xyz','uv','visibility')}
 rows.append(dict(name=name,frames=len(a['xyz']),**stats))
 assert max(stats.values())<1.e-6,(k,stats)
print(rows);(R/'Check/encoder.json').write_text(json.dumps(rows,indent=1))
