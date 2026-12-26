"""Extract matched features of the static scene without masks or a known time correspondence.
The fixed-camera median background discards regions moving in that view."""
from features import *
def transfer(frames,samples,back):
 n=len(frames);obs=np.full((n,len(back),2),np.nan,np.float64)
 age=np.full((n,len(back)),999,int)
 for sample in samples:
  if len(sample['ids'])<22 or sample['other']<6 or sample['hull']<.06:continue
  start=sample['index']
  obs[start,sample['ids']]=sample['uv'];age[start,sample['ids']]=0
 # Carry inlier keypoints forward and back, with cycle and patch checks.
 for seq in (range(1,n),range(n-2,-1,-1)):
  di=seq.step
  for i in seq:
   last=i-di
   use=np.flatnonzero((age[last]<45)&(age[last]+1<age[i]))
   if not len(use):continue
   a=obs[last,use].astype('f')
   opt=dict(winSize=(19,19),maxLevel=3,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,16,.015))
   b,f,e=cv2.calcOpticalFlowPyrLK(frames[last],frames[i],a,None,**opt)
   c,g,q=cv2.calcOpticalFlowPyrLK(frames[i],frames[last],b,None,**opt)
   ok=(f[:,0]>0)&(g[:,0]>0)&(np.linalg.norm(c-a,axis=1)<.65)&(e[:,0]<18)&(b>5).all(1)&(b<[1915,1075]).all(1)
   idx=use[ok];obs[i,idx]=b[ok];age[i,idx]=age[last,idx]+1
 return obs,age
def process(a,b,out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 st=time.monotonic()
 cfg=dict(A=digest(a),B=digest(b),script=digest(Path(__file__)),features=digest(Path(__file__).with_name('features.py')))
 f=out/'tracks.npz'
 if f.exists():
  meta=json.loads((out/'tracks.json').read_text());assert meta['cfg']==cfg and digest(f)==meta['sha'];return
 aa=read(a);bb=read(b,step=7)
 back,samples=scan(aa,bb)
 obs,age=transfer(aa,samples,back)
 key=np.array([[s['index'],s['raw'],len(s['ids']),s['other'],s['hull']]for s in samples])
 np.savez_compressed(f,back=back,obs=obs,age=age,keys=key)
 info=dict(cfg=cfg,n=len(aa),seconds=time.monotonic()-st,sha=digest(f),counts=key.tolist())
 (out/'tracks.json').write_text(json.dumps(info,indent=2))
 print('TRACKS',len(aa),np.percentile((age<999).sum(1),[0,25,50,90,100]),info['seconds'],flush=True)
if __name__=='__main__':process(*sys.argv[1:])

