from pathlib import Path
import json,numpy as np,cv2,math
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial.transform import Rotation as R
L=Path(__file__).resolve().parents[1];D=L/'Build';S=L/'Source'
lines=[json.loads(t) for t in (S/'full.jsonl').read_text().splitlines()]
first=422;skip=first-lines[0]['frame']
sel=lines[skip:skip+181]
assert [r['frame'] for r in sel]==list(range(first,first+181))
tracks=[]
for hand in [1,0]:
 prev=None;hands=[]
 for r in sel:
  opts=[h for h in r['hands'] if h['is_right']==bool(hand)]
  def total(h):
   w=np.array(h['joints2d'])[0]
   return h['score']-(.0015*np.linalg.norm(w-prev) if prev is not None else 0.)
  h=max(opts,key=total);prev=np.array(h['joints2d'])[0];hands.append(h)
 tracks.append(hands)
 print('track',hand,len(set(h['track_id'] for h in hands)),np.percentile([float(h['score']) for h in hands],[0,50,100]))
def arr(key):return np.array([[t[key] for t in hands] for hands in tracks]).transpose(1,0,*range(2,2+np.array(tracks[0][0][key]).ndim))
def unit(z):return z/(1e-8+np.linalg.norm(z,axis=-1,keepdims=True))
def smooth(z,sigma):
 return gaussian_filter1d(median_filter(z,size=(3,)+(1,)*(z.ndim-1),mode='nearest'),sigma,axis=0,mode='nearest')
def basis(q):
 u=unit((q[...,9,:]+q[...,13,:])*.5)
 d=unit(np.cross(u,q[...,5,:]-q[...,17,:]))
 return np.stack([d,u,np.cross(d,u)],-1)
raw=arr('joints3d')*[100,-100,-100];xy=arr('joints2d')
p=raw-raw[:,:,:1];q=basis(p)
F=np.diag([-1.,1.,1.]);local=p@q;local[:,1]=local[:,1]@F
track=smooth(local,1.45)
orient=R.from_matrix(smooth(q,1.35).reshape(-1,3,3)).as_matrix().reshape(len(q),2,3,3)
uv=smooth(xy,1.18)
print('geometry',p.shape,track.shape,uv.shape)
for i in [0,33,64,81,90,105,121,138,151,160,172,178]:
 print(i+first,'forearm',np.round(orient[i,:,:,0],2).tolist(),'wrist',uv[i,:,0].round().tolist(),'tip4',uv[i,:,4].round().tolist(),'8',uv[i,:,8].round().tolist(),'12',uv[i,:,12].round().tolist())
 print('    contact',np.round(arr('contact_fingers')[i],2).tolist())
np.savez(D/'tracks.npz',raw=raw,xy=xy,uv=uv,local=track,H=orient,contacts=smooth(arr('contact_fingers'),1.5),first=first,frames=np.arange(first,first+181))
(S/'FAH-raw.jsonl').write_text(''.join(json.dumps(i)+'\n' for i in sel))
cap=cv2.VideoCapture(str(S/'Singh-6364305-720.mp4'));cap.set(1,first)
src=[]
for j in range(181):
 ok,im=cap.read();assert ok
 src.append(im[180:714,280:1070].copy())
cap.release();sen=np.asarray(src)
np.save(D/'source.npy',sen)
cap=cv2.VideoCapture(str(S/'Singh-6364305-1080.mp4'));cap.set(1,first//2)
ratios=[]
for j in range(90):
 ok,im=cap.read();assert ok
 k=cv2.resize(im,(1280,720),interpolation=cv2.INTER_AREA)[180:714,280:1070]
 ratios.append([np.mean(cv2.absdiff(h,k)) for h in [sen[2*j],sen[2*j+1]]])
cap.release()
print('HD->720 same time vs plus 1f',np.median(ratios,0),sum(a<b for a,b in ratios))
print('Cadence',np.median([np.mean(cv2.absdiff(a,b)) for a,b in zip(src,src[1:])][::2]),np.median([np.mean(cv2.absdiff(a,b)) for a,b in zip(src,src[1:])][1::2]))
np.savetxt(D/'timing.csv',np.c_[np.arange(180),np.arange(180)*1001/60000,np.arange(first,first+180),np.arange(first,first+180)*1001/60000],delimiter=',',fmt=['%d','%.6f','%d','%.6f'],header='UE_frame,seconds,video_frame,video_time',comments='')
