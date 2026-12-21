import json
from skeleton import *
from score import read
from aggregate import pool,merge
def make(name,variant):
 d=R/'Runs'/name;data=dict(np.load(d/'fusion.npz'))
 w=np.load(R/'Models'/(variant+'.npz'))
 t,p=prediction(data,w);u=project(t,data['focal'],data['size'])-project(data['xyz'],data['focal'],data['size'])+data['uv']
 np.savez(d/'candidate.npz',**dict(data,xyz=t,uv=u))
 a=pool(name,'candidate');m=merge([a])
 print(name,'PCK',m['tip20'],'P50',m['tipLocalMm']['median'],'P95',m['tipLocalMm']['p95'],'absolute',m['tipAbsoluteMm']['median'],'direction',m['directionDegrees']['median'],'span',m['wristSeparationErrorMm']['median'],'pinch',m['pinch']['f1'])
 return a
if __name__=='__main__':
 a=merge([make(k,sys.argv[1])for k in ['Zip','Desk','Braid','Domino']])
 print('weighted',a['tip20'],a['tip30'],a['tipLocalMm'],a['pinch'],a['directionDegrees'])
 (R/'Check'/(sys.argv[1]+'.json')).write_text(json.dumps(a,indent=2))