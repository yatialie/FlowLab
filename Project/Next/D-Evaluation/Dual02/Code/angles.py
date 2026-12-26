"""Supplemental fixed cameras. Vary both the lens and axis with UE's legacy side, overhead and front modes."""
from calibrate import *
def read(mode):
 folder=render/('Plate'+str(mode))
 proof=json.loads((folder/'proof.json').read_text())
 pts=[]
 for i,digest in enumerate(proof['images']):
  path=folder/('%06d.jpg'%i)
  assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
  pts.append(detect(path))
 return pts,proof['facts'][-1]
if __name__=='__main__':
 a,_=read(0)
 data={}
 for mode,h in [(1,72),(2,62),(3,82)]:
  kb=K0.copy();kb[0,0]=kb[1,1]=1920/np.tan(np.radians(h/2))
  b,log=read(mode)
  pairs=list(zip(a,b))
  def eligible(sub):
   return [(x,y) for x,y in sub if min(len(x[0]),len(y[0]))>=12 and np.ptp(y[0][:,2])<.1]
  train=eligible(pairs[:12]);val=eligible(pairs[12:])
  result={}
  if len(train)>=4 and len(val)>=2:
   p,rms=estimate(train,K0,kb)
   e=check(p,val,K0,kb)
   result['knownK']=dict(center=(-mat(p).T@p[3:]).tolist(),R=mat(p).tolist(),T=p[3:].tolist(),fitRMS=rms,predictPx=stats(e))
  assert float(log.split('HFOV=')[1])==h

  truth=eval_only(log,result,h)
  entry=dict(hfov=h,log=log,markers=[len(obj)//4 for obj,u in b],train=len(train),test=len(val),**truth)
  data['S'+str(mode)]=entry
  print(mode,entry)
 (D/'Checks/angles.json').write_text(json.dumps(data,indent=2,allow_nan=False))

