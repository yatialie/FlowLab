import numpy as np,sys
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'Build'
name=sys.argv[1] if len(sys.argv)>1 else 'pass1'
a=np.load(D/(name+'diag.npz'));b=np.load(D/'events.npz');d=np.load(D/(name+'.npz'))
print('Min desk mm, frame, min paper mm',a['meshmin'].min(0)*10,a['meshmin'].argmin(0)+422,a['maximum'].min(0)*10)
print('exact marker projection px',np.percentile(d['err'],[25,50,75,95,100]))
for k in [0,1]:
 for j in range(5):
  for o in range(4):
   t=b['tags'][:,k,j,o]>.70
   if t.sum()==0:continue
   r=a['close'][t,k,j,o]
   y=a['loc'][t,k,j]
   print('RL'[k],'IMRPT'[j],['over','short','lip','under'][o],np.flatnonzero(t)[[0,-1]]+422,'mm',np.percentile(r*10,[0,50,95,100]).round(2),'worst',np.flatnonzero(t)[abs(r).argmax()]+422,'coords',np.median(y,0).round(1))
for i in [0,33,64,83,87,92,96,111,116,121,131,141,150,160,168,174,179]:
 print(i+422,'RI/M/T',a['loc'][i,0,[0,1,4]].round(2).tolist(),'LRT',a['loc'][i,1,[2,4]].round(2).tolist(),'z',d['P'][i,:,0,2].round(2).tolist())
for k in [0,1]:
 print('finger speed acceleration',k,(np.linalg.norm(np.diff(d['J'][:,k],axis=0,n=2),axis=-1)).max(),np.unravel_index(np.linalg.norm(np.diff(d['J'][:,k],axis=0,n=2),axis=-1).argmax(),(179,5,4)))
