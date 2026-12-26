"""Isolated Head03 frontend and kinematics solver. Original modules stay read-only."""
from dual import *
def write(name,s):(L/'Scripts'/name).write_text(s,encoding='utf8')
for name in ['bind.py','ray_eval.py','joints_eval.py']:
 write(name,(PREV/'Scripts'/name).read_text(encoding='utf8'))
s=(PREV/'Scripts/evidence.py').read_text('utf8')
start=s.index(" folder=J/");end=s.index(' C0,R0=',start)
s=s[:start]+''' folder=J/(k+'-'+cam)
 spec=load(folder/'ready.json')
 n=spec['frames']
 if k in SCENES:
  file=D/'Original'/(k+'-'+cam+'.mp4')
  K=np.repeat(np.array(load(I/(k+'.json'))['optics'][cam])[None],n,0)
 else:
  file=folder/'sequential.mp4'
  K=np.load(L/'Recordings'/k/'timing.npz')['K']
 assert sha(file)==spec['detectorInput']
 fx=float(np.median(K[:,0,0]));center=np.median(K[:,:2,2],0)
'''+s[end:]
s=s.replace("cal[cam]","spec['detectorInput']").replace("cut=np.load(folder/'cuts.npz')['cuts'];assert not cut[1:].any()","cut=np.load(folder/'cuts.npz')['cuts']")
s=s.replace(" rays=unit(np.concatenate([(pix-center)/fx,"," origin=K[:,None,None,:2,2];focus=np.stack((K[:,0,0],K[:,1,1]),1)[:,None,None,:]\n rays=unit(np.concatenate([(pix-origin)/focus,")
s=s.replace("assert len(j),'At least one stable pose per hand needed for this capture'","if not len(j):continue")
s=s.replace(" x,pix,viz=map(mix,range(3))",""" x,pix,viz=map(mix,range(3))
 # Unobserved sides have zero weight and remain invalid. A neutral dummy basis prevents a singular matrix.
 for hand in range(2):
  if not obs[:,hand].any():
   side=1-hand
   if not obs[:,side].any():raise ValueError('No hand observations in this take')
   x[:,hand]=x[:,side];x[:,hand,:,0]*=-1
   pix[:,hand]=pix[:,side];pix[:,hand,:,0]=center[0]*2-pix[:,hand,:,0]
""")
write('evidence.py',s)
s=(PREV/'Scripts/recover.py').read_text(encoding='utf8')
s=s.replace(" avg=fill((B*weights[...,None,None]).sum(0),ok)"," avg=fill((B*weights[...,None,None]).sum(0),ok)\n for side in range(2):\n  if not ok[:,side].any():avg[:,side]=B[0,:,side]")
s=s.replace('def fit(recs,steps=240):','def fit(recs,steps=240,depth=None):')
s=s.replace(' v=ft(valid)',''' if depth is not None:
  z0=ft(depth['target'])
  importance=ft(depth['weight'])
 v=ft(valid)''')
s=s.replace('  # Flexion bounds','''  if depth is not None:
   # A depth pixel sees a surface, not the bone center. Robust axial residuals never create a hand.
   dz=key[...,2]-z0
   loss+=((torch.sqrt(1.+(dz/1.05)**2)-1.)*2.205*importance).sum()
  # Flexion bounds''')
write('recover.py',s)

