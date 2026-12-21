import numpy as np,json
from scipy.sparse import coo_matrix,diags
def refine(D,v,w):
 # Shape knuckles and extensor tendons, feather the carpal and thenar transition zones.
 p=v.copy()
 x,y,z=p.T
 face=json.load(open(D/'faces.json'))
 i,j=np.array([(i,j) for f in face for i,j in zip(f,f[1:]+f[:1])]).T
 r=1/np.maximum(.13,np.linalg.norm(p[i]-p[j],axis=1))
 b=coo_matrix((r,(i,j)),shape=(len(v),len(v))).tocsr()
 b=diags(1/np.clip(np.array(b.sum(1)).flatten(),1e-6,None))@b
 def bell(x):return np.exp(-x*x)
 tend=np.zeros(len(v))
 for k,kn in enumerate([2.88,.99,-.96,-2.68]):
  d=z-kn*(.46+.54*np.clip(y/7.5,0,1))-.04*np.sin(.8*y+k)
  tend+=bell(d/(.204+.09*bell((y-7)/1.7)))*(.071+.045*bell((y-7.45)/.57))-.014*bell((abs(d)-.47)/.23)
 vis=np.clip((x+.46)*1.26,0,1)*bell((y-3.58)/4.32)
 p[:,0]+=vis*tend
 # Retain individual fingertip masses. Smooth only skin near wrist and thumb base.
 zone=np.maximum(.86*bell(y/2.38),.82*bell((y-3.45)/2.29)*bell((z-2.04)/2.3))
 blend=zone*.56
 W=w.copy()
 for _ in range(5):
  W+=blend[:,None]*(b@W-W)
 W[W<.002]=0;W/=W.sum(1)[:,None].clip(1.e-6)
 fade=zone*.49
 for _ in range(2):
  t=p+fade[:,None]*(b@p-p)
  p=t-.42*fade[:,None]*(b@t-t)
 return p,W
