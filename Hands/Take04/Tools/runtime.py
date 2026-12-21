from pathlib import Path
from scipy.spatial.transform import Rotation as Rot
import csv,numpy as np,json,sys
L=Path(__file__).resolve().parents[1];D=L/'Build'
take=sys.argv[1];anim=sys.argv[2]
cam=sys.argv[3] if len(sys.argv)>3 else 'Player'
p=Path(cam)
if not p.is_absolute():p=L/'NightShift'/'Saved'/'Proof'/cam
names=json.loads((D/'bones.json').read_text());idx={s:i for i,s in enumerate(names)}
src=dict(np.load(D/(take+'-rig.npz')))
F=np.diag([1,-1,1.]);w=np.zeros((181,len(names),10),float)
with (p/'Bones.csv').open('r',encoding='utf-8-sig') as inp:
 rows=csv.reader(inp);next(rows)
 for row in rows:
  if row[1] in idx:w[int(row[0]),idx[row[1]]]=list(map(float,row[2:]))
ids=np.where(w[:,0,-1]>0)[0]
assert np.all(w[ids,:,-1]>.9)
W=w[ids]
P=W[:,:,:3]@F;Q=F@Rot.from_quat(W[:,:,3:7].reshape(-1,4)).as_matrix().reshape(*W.shape[:2],3,3)@F
tgt=src['P'][ids];ori=src['Q'][ids]
e=np.linalg.norm(P-tgt,axis=2)*10
ang=Rot.from_matrix((ori.transpose(0,1,3,2)@Q).reshape(-1,3,3)).magnitude().reshape(W.shape[:2])*57.29578
print(cam,'N',len(ids),'end',ids[-1],'scale',W[:,:,7:].min(),W[:,:,7:].max())
def metric(x,offset=0):
 i,j=np.unravel_index(x.argmax(),x.shape)
 return np.percentile(x,[0,50,95,99,100]).round(6),ids[i],names[j+offset]
print('UE max trans mm',metric(e),'angle deg',metric(ang))
print('Hand',metric(e[:,:34]),'angles',metric(ang[:,:34]))
print('paper',metric(e[:,34:],34),metric(ang[:,34:],34))
if ang.max()>3:print('matrix pivot',ori[0,0],Q[0,0],ori[0,34],Q[0,34])
np.savetxt(L/'Review'/(take+'-'+p.name+'-bones.csv'),np.stack([ids,e[:,:34].max(1),ang[:,:34].max(1),e[:,34:].max(1),ang[:,34:].max(1)],1),header='video_frame,max_hand_translation_mm,max_hand_angle_deg,max_paper_translation_mm,max_paper_angle_deg',fmt='%.7f',delimiter=',',comments='')
if len(ids)==180:
 dat=dict(np.load(D/(anim+'.npz')))
 dat['Q'][:180]=Q[:,:34].reshape(180,2,17,3,3);dat['P'][:180]=(P[:,:34]-[0,0,.0775]).reshape(180,2,17,3)
 dat['paperP']=P[:,34:]-[0,0,.0775];dat['paperQ']=Q[:,34:]
 np.savez(D/('runtime_'+take+'.npz'),**dat)
