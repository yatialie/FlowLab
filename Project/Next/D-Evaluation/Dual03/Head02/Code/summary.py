"""Aggregate the predeclared three full runs without optimizing their scale to UE."""
from judge import *
from align import find
cases=['Room','Other','Fast']
def summary():
 saved=load(E/'spatial.json')
 rows=[];recovered={};frames=0;samples=0;proj=[]
 for k in cases:
  d=J/k;gt=truth(k);h=np.load(d/'blind.npz')['h']
  good=np.isfinite(h[:,0,0]);v=h[good];real=gt[good]
  cfg=load(d/'scale.json')
  assert sha(d/'metric.npz')==cfg['metric']
  p=load(E/(k+'-offsets.json'))
  residual=[z['estimate']['offset']-z['injected'] for z in p]
  a=dict(np.load(J/(k+'-A')/'rays.npz'));wrong=next(j for j in cases if j!=k)
  b=dict(np.load(J/(wrong+'-B')/'rays.npz'))
  fault=find(a,b,h,0)
  recovered[k]=dict(offset=cfg['sync']['offset'],cost=cfg['sync']['cost'],residual=residual,wrong=wrong,wrongScore=fault['cost'],wrongOffset=fault['offset'])
  frames+=len(h);samples+=len(v)
  pre=cfg['s'];single=saved[k]['firstLengthScale']
  for tag,x in [('video',pre),('oneDistance',single),('minus2',.98*single),('plus2',1.02*single),('minus5',.95*single),('plus5',1.05*single)]:
   t,e=metric(v,real,x)
   rows.append((k,tag,t,e))
  rs=np.load(d/'blind.npz');xyz=rs['xyz']
  # Verify projection invariance for all registered poses and all reconstructed points at positive depth.
  for m in v:
   xx=(xyz-m[:3,3])@m[:3,:3]
   visible=xx[:,2]>.1
   px=xx[visible,:2]/xx[visible,2:]*rs['focal'][0]
   for scale in (.5,1.8,2):
    alt=(scale*xyz[visible]-scale*m[:3,3])@m[:3,:3]
    duv=alt[:,:2]/alt[:,2:]*rs['focal'][0]-px
    proj.append(float(abs(duv).max()))
 def group(names):
  out={}
  for tag in ['video','oneDistance','minus2','plus2','minus5','plus5']:
   x=np.concatenate([row[2] for row in rows if row[0]in names and row[1]==tag])
   y=np.concatenate([row[3] for row in rows if row[0]in names and row[1]==tag])
   out[tag]=dict(origin=stats(x),probe=stats(y),below10=int((y<10).sum()))
  return out
 record=dict(sync=recovered,frames=frames,valid=samples,reprojectionMax=max(proj),all=group(cases),actions=group(cases[:2]))
 save(E/'summary.json',record)
 print('sync',recovered);print('px',max(proj))
 for tag,item in record['all'].items():print(tag,item['probe'],item['below10'])
def pictures():
 for k in ('Room','Front','Side','Bare','Dim','Other','Fast'):
  for c,d in zip('AB',sources(k)):
   f=d/'000012.jpg'
   if not (D/'Proof'/f'{k}-{c}.jpg').exists():
    run(['ffmpeg','-y','-v','error','-i',f,'-vf','scale=1280:720','-q:v','2',D/'Proof'/f'{k}-{c}.jpg'])
if __name__=='__main__':summary();pictures()

