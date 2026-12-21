"""Same-skeleton kinematics: world transforms are read back from the engine AFTER all capture."""
from scoring import *
def same_read(k,f,variant=""):
 key=variant+k+str(f);p=B/('Aligned'+key);names=load(Q/'neutral.json')['bones']
 idx=[names.index(n)for pair in components(k)for n in pair]
 r=np.fromfile(p/'poses.bin',np.dtype([('frame','i4'),('poses','f4',(len(names),7))]))
 proof=load(p/'complete.json')
 assert np.array_equal(r['frame'],np.arange(proof['frames']))and sha(p/'poses.bin')==proof['file']
 fix=np.load(Q/(k+'-truth.npz'));rot0=fix['angles'];lengths=fix['lengths']
 xyz=r['poses'][:,idx,:3].astype(float).reshape(-1,2,16,3)
 orient=Rot.from_quat(r['poses'][:,idx,3:].reshape(-1,4)).as_matrix().reshape(len(xyz),2,16,3,3)
 tips=xyz[:,:,3::3]+orient[:,:,3::3,:,0]*np.array([1.,-1.])[None,:,None,None]*lengths[None,:,:,None]
 fingers=xyz[:,:,1:].reshape(len(r),2,5,3,3)
 joints=np.concatenate([xyz[:,:,:1],np.concatenate([fingers,tips[:,:,:,None]],3).reshape(len(r),2,20,3)],2)
 cam=joints[...,[0,2,1]]*[1,-1,-1]
 a=lens(k,f,other=cam,variant=variant);on=a['valid'];gt=a['ref']
 # Compare rotations at the same native joint axes. First joint at each digit uses palm as parent.
 parents=[0 if j%3==0 else j for j in range(15)]
 local=lambda z:tr(z[:,:,parents])@z[:,:,1:]
 angular=np.rad2deg(Rot.from_matrix((tr(local(rot0))@local(orient)).reshape(-1,3,3)).magnitude()).reshape(len(xyz),2,15)
 angular[~on]=np.nan
 a['localDeg']=angular;a['ueRot']=orient
 # Verify the hand skeleton has not been resized per pose.
 length=lambda d:mag(np.diff(d[:,:,1:].reshape(len(d),2,5,4,3),axis=3))
 dl=np.abs(length(gt)[on]-length(cam)[on])*10
 assert np.max(dl,initial=0)<.02
 alone=fk(D/'Cases'/key/'UE-pose.bin')
 assert np.max(mag(alone[on][:,0]-cam[on][:,0]),initial=0)*10<.01
 return a
def summarize(a,common):
 m=score(a,common);m.update(localRotationDeg=stat(a['localDeg']),localOnShared=stat(a['localDeg'][common]))
 m['fingers']={finger:tipstats(a,(np.arange(5)==idx)[None,None,:])for idx,finger in enumerate(['thumb','index','middle','ring','little'])}
 return m
def fill():
 action={};sessions={};pooled={};fullcommon=[];visibleAll=[]
 for k in MOVES:
  data={f:same_read(k,f)for f in FOVS}
  common=np.logical_and.reduce([u['full']&u['valid']for u in data.values()])
  visible=np.logical_and.reduce([u['full']for u in data.values()])
  fullcommon.append(common);visibleAll.append(visible)
  for f,u in data.items():
   key=k+str(f);action[key]=u
   dest=D/'Cases'/key
   cp(B/('Aligned'+key)/'poses.bin',dest/'rebound.bin')
   cp(B/('Take'+key)/'poses.bin',dest/'template.bin')
   cp(B/('Aligned'+key)/'complete.json',dest/'rebound.json')
   cp(B/('Take'+key)/'complete.json',dest/'native.json')
   sessions[key]=summarize(u,common)
   sessions[key]['commonFrameTips']=tipstats(u,visible[...,None])
   np.savez_compressed(E/(key+'-same.npz'),**u)
  cp(Q/(k+'-items.npz'),E/(k+'-occlusion.npz'))
 for f in FOVS:
  a={name:np.concatenate([action[k+str(f)][name]for k in MOVES])for name in u}
  pooled[str(f)]=summarize(a,np.concatenate(fullcommon))
  pooled[str(f)]['commonFrameTips']=tipstats(a,np.concatenate(visibleAll)[...,None])
  print('SAME UE SKELETON',f,pooled[str(f)]['allTips']['hitPct'],pooled[str(f)]['sharedTips']['hitPct'],pooled[str(f)]['hingeDeg']['mean'],flush=True)
 store(E/'Rebound.json',dict(time=now(),shots=sessions,views=pooled,detail='Reference and reconstructed UE mannequin read back in engine, not pose array previews. Matched side/time with no per-frame registration beyond subtraction of each own wrist. No pose-oracle adjustments.'))
 with (E/'rebound-per-hand.csv').open('w',encoding='utf-8-sig',newline='')as out:
  wr=csv.writer(out);wr.writerow('source hfov frame seconds side projected_points item_blocked_tips wrist_in_frame eligible active direct wrist_mm palm_deg hinge_mae_deg segment_local_deg_mean true_centre_mm_mean relief_hits20 relative_thumb_mm relative_index_mm relative_middle_mm relative_ring_mm relative_little_mm'.split())
  def nice(v):return round(float(v),5) if np.isfinite(v)else ''
  for k in MOVES:
   for f in FOVS:
    a=action[k+str(f)]
    for i,h in np.ndindex(a['valid'].shape):
     wr.writerow([k,f,i,nice(i/60),'LR'[h],int(a['mask'][i,h].sum()),int(a['blocked'][i,h,4::4].sum()),int(a['mask'][i,h,0]),int(a['hint'][i,h]),int(a['valid'][i,h]),int(a['obs'][i,h]),nice(a['wrist'][i,h]),nice(a['palm'][i,h]),nice(a['hinge'][i,h].mean()),nice(a['localDeg'][i,h].mean()),nice(a['centres'][i,h].mean()),int(a['pck'][i,h].sum()),*map(nice,a['tip'][i,h])])
if __name__=='__main__':
 if len(sys.argv)>1:
  for key in sys.argv[1:]:
   f=next(u for u in FOVS if key.endswith(str(u)))
   s=score(same_read(key[:-len(str(f))],f))
   print(key,s['allTips'],s['wristMm']['median'],s['hingeDeg']['mean'])
 else:fill()
