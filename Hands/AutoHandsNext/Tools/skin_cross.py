from skincheck import *
import sys,time,json
root=Path(sys.argv[1]);report={}
for case in ['Tiles','Staple','Desk','Zip','Braid','Domino']:
 src=root/'Reruns'/case/'final.npz'
 m=dict(np.load(src));p,q,_,_=resolve(m)
 t=run(mtx(p,q),m['valid'],threads=4)
 before=int((m['intersections']>0).sum());after=int((t[:,:,0].max(1)>0).sum())
 report[case]=dict(n=len(t),before=before,after=after,peak=int(t[:,:,0].max()))
 print(case,report[case],flush=True)
(L/'Check/mesh_pair_qa.json').write_text(json.dumps(report,indent=2))
