"""Read references after prediction. Different views of occlusion are scored separately."""
from score import *
from skeleton import bones,unit
def load_reference(name):
 if name in ('Blindfold','Sweep'):
  tags=json.loads((ROOT/'Bench'/('occlusion.json' if name=='Blindfold' else 'sweep.json')).read_text())['parts']
  clips=[]
  for c in tags:
   p,u,w,k=target(ROOT/'Bench/unseen'/(c['seq']+'.hdf5'));s=slice(c['start'],c['start']+c['count'])
   clips.append((p[s],u[s],w[s]))
  return (*[np.concatenate(a)for a in zip(*clips)],k)
 file=ROOT/'Bench'/(name+'.hdf5')
 if not file.exists():file=ROOT/'Bench/unseen'/(name+'.hdf5')
 return target(file)
def masks(name):
 p,u,c,K=load_reference(name);w,h=1920,1080
 bound=(p[...,2]>.05)&(u[...,0]>=0)&(u[...,1]>=0)&(u[...,0]<w)&(u[...,1]<h)&np.isfinite(p).all(-1)
 valid=bound&(c>=.5)
 hand=valid[:,:,0]&(valid.sum(-1)>=8)
 vt=(valid[:,:,tips]&hand[...,None])
 q={'official':vt,'low_reference':(bound[:,:,tips]&hand[...,None]&(c[:,:,tips]<.5)&(c[:,:,tips]>=.15))}
 if name=='Blindfold':
  m=np.load(ROOT/'Bench/occlusion.npz')['rows'];x=u[:,:,:,0];y=u[:,:,:,1];left,top,right,bottom=[m[:,k,None,None] for k in (3,4,5,6)]
  occ=(x>left+4)&(x<right-4)&(y>top+4)&(y<bottom-4)
  occluded=vt&occ[:,:,tips]
  q.update(occluded=occluded,palm_visible=occluded&~occ[:,:,0:1],wrist_hidden=occluded&occ[:,:,0:1],no_mask=vt&(right==0),over_half_hidden=occluded&(occ.sum(-1,keepdims=True)>=11))
  for k in [3,6,9,12,15]:q['dur'+str(k)]=occluded&(m[:,7,None,None]==k)
 if name=='Sweep':
  m=np.load(ROOT/'Bench/ellipses.npy');x=u[:,:,:,0];y=u[:,:,:,1]
  xx,yy,rx,ry=[m[:,i,None,None] for i in range(4)]
  occ=(((x-xx)/(rx-4).clip(1))**2+((y-yy)/(ry-4).clip(1))**2<1)&(rx>0)
  occluded=vt&occ[:,:,tips]
  q.update(occluded=occluded,palm_visible=occluded&~occ[:,:,0:1],wrist_hidden=occluded&occ[:,:,0:1],no_mask=vt&(rx==0),over_half_hidden=occluded&(occ.sum(-1,keepdims=True)>=11))
  for k in [4,7,10,13,16]:q['dur'+str(k)]=occluded&(m[:,4,None,None]==k)
 return p,u,c,q,hand
def evaluate(name,folder):
 x,uv,o,v,s,d=read(folder/'fusion.npz')
 p,u,c,masks0,hand=masks(name)
 delta=norm((x-x[:,:,:1])-(p-p[:,:,:1]))[:,:,tips]*1000
 wp=norm(x[:,:,0]-p[:,:,0])*1000
 absolute=norm(x-p)[:,:,tips]*1000
 angle=np.rad2deg(np.arccos((unit(x[:,:,tips]-x[:,:,tips-3])*unit(p[:,:,tips]-p[:,:,tips-3])).sum(-1).clip(-1,1)))
 res={}
 for k,allow in masks0.items():
  n=int(allow.sum())
  if not n:continue
  def section(gate,deficit):
   z=allow&gate[...,None];e=delta[z];a=absolute[z];ang=angle[z]
   den=n if deficit else max(1,int(z.sum()))
   return dict(eligible=n,observations=int(z.sum()),hits20=int((e<20.).sum()),pck=round(100.*float((e<20.).sum())/den,3),hits30=int((e<30.).sum()),median=round(float(np.median(e)),3) if len(e) else None,p95=round(float(np.percentile(e,95)),3) if len(e) else None,absolute=round(float(np.median(a)),3)if len(a)else None,ray=round(float(np.median(ang)),3)if len(a)else None)
  res[k]={'direct':section(o,True),'completed':section(v,True),'inferred':section(v&~o,False)}
 res['observed']=int((o&hand).sum());res['hand_opportunities']=int(hand.sum())
 res['unseen']=int((~v&hand).sum());res['filled']=int((v&~o&hand).sum())
 res['bone_length_sd_mm']=float(np.mean(np.nanstd(norm(bones(x[v])),axis=0))*1000) if v.any() else None
 return res
def check(name,tag='Motion'):
 a=ROOT/'Runs'/name
 rows={s:evaluate(name,folder) for s,folder in [('prior',a),('current',a/tag)]}
 for k,r in rows['prior'].items():
  if not isinstance(r,dict):continue
  z=rows['current'][k]
  print(name,k,r['direct']['eligible'],str([r['direct']['pck'],r['completed']['pck']]),'=>',str([z['direct']['pck'],z['completed']['pck']]),'median',r['completed']['median'],z['completed']['median'],'inferred',z['inferred']['observations'],flush=True)
 (ROOT/'Check'/(name+'-'+tag+'.json')).write_text(json.dumps(rows,indent=2))
 return rows
if __name__=='__main__':
 for k in sys.argv[1:]:check(k)
