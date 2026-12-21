"""Read sensor labels only in this separate, post-estimation metric suite."""
from stages import R
from pathlib import Path
from score import read,target,tips
from fusion import norm,unit
import json,sys,numpy as np,cv2
V=R.parent/'AutoHandsNext'
def refs():
 plan=json.loads((V/'Bench/heldout_screen.json').read_text());rows=[]
 for spec in plan['source']:
  p,u,c,k=target(V/'Bench/unseen'/(spec['name']+'.hdf5'));idx=slice(spec['start'],spec['start']+spec['count'])
  rows.append((p[idx],u[idx],c[idx]))
 p,u,c=[np.concatenate(x) for x in zip(*rows)]
 ok=(p[...,2]>.05)&(c>=.5)&((u>0)&(u<[1920,1080])).all(-1)
 use=ok[:,:,tips]&(ok.sum(-1)>=8)[...,None]&ok[:,:,:1]
 polys=np.load(V/'Bench/heldout_panel.npy')
 blocked=np.zeros_like(ok)
 for i,q in enumerate(polys):
  if np.all(q==-1):continue
  for h in range(2):
   blocked[i,h]=[cv2.pointPolygonTest(q.astype('f'),tuple(k.astype('f')),True)>4. for k in u[i,h]]
 return p,u,c,dict(all=use,covered=use&blocked[:,:,tips],wrist=use&blocked[:,:,tips]&blocked[:,:,:1])
def evaluate(path):
 x=dict(np.load(path));rig='kps' in x
 p,uv,conf,parts=refs()
 if rig:
  y=x['kps'][:,::-1][:,:,np.argsort(np.r_[0,5:21,1:5])]/(100*float(x['scale']))
  active=x['valid'][:,::-1];obs=x['obs'][:,::-1]
 else:y=x['xyz'];active=x['valid'];obs=x['obs']
 delta=1000*norm((p-p[:,:,:1])-(y-y[:,:,:1]))[:,:,tips]
 an=np.rad2deg(np.arccos(np.sum(unit(y[:,:,tips]-y[:,:,tips-3])*unit(p[:,:,tips]-p[:,:,tips-3]),-1).clip(-1.,1.)))
 table={}
 for name,mask in parts.items():
  avail=mask&active[...,None];hits=avail&(delta<20.)
  row=dict(eligible=int(mask.sum()),measured=int((mask&obs[...,None]).sum()),tracked=int(avail.sum()),directHits=int((hits&obs[...,None]).sum()),hits=int(hits.sum()),p20=round(100.*hits.sum()/mask.sum(),3),median=float(np.median(delta[avail])),angles=float(np.median(an[avail&(conf[:,:,tips-3]>=.5)])))
  table[name]=row
 assert table['covered']['eligible']==985
 print(str(path),[(k,x['hits'],x['p20'],round(x['median'],1),round(x['angles'],2))for k,x in table.items()])
 return table
if __name__=='__main__':
 for f in sys.argv[1:]:evaluate(f)