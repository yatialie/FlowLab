"""After-only error breakdown. Never imported from tracking, calibration or motion export."""
from heldout_result import read_ref,tips,read,cv2,np,json,norm,R,B,snapshot,sha,map_joints
from pathlib import Path
from fusion import runs
import csv
q=R/'Check'
def measure():
 lock=json.loads((q/'heldout_lock.json').read_text())
 assert lock['files']==snapshot()
 base=R/'Runs/Screen';d=base/'Selected'
 state=json.loads((q/'heldout_end.json').read_text())
 assert sha(d/'Tracked/fusion.npz')==state['motion']
 p,u,c=read_ref();rects=np.load(B/'heldout_panel.npy')
 visible=((u>=0)&(u<np.array([1920,1080]))).all(-1)&(p[...,2]>.05)&(c>=.5)
 ref=visible[:,:,0]&(visible.sum(-1)>=8)
 vt=ref[...,None]&visible[:,:,tips]
 cover=np.zeros_like(visible);duration=np.zeros(len(rects),int);age=np.zeros(len(rects),int);burst=np.zeros(len(rects),int)
 for k,(a,b) in enumerate(runs(~(rects==-1).all((1,2)))):
  duration[a:b]=b-a;age[a:b]=np.arange(1,b-a+1);burst[a:b]=k+1
  for i in range(a,b):
   for j in range(2):
    cover[i,j]=np.array([cv2.pointPolygonTest(rects[i].astype(np.float32),tuple(x.astype('f')),True)>4. for x in u[i,j]])
 mask=vt&cover[:,:,tips]
 parts={'all':mask}
 digits=['Thumb','Index','Middle','Ring','Little']
 for i,k in enumerate(digits):parts[k]=mask&(np.arange(5)==i)[None,None,:]
 parts['wristCovered']=mask&cover[:,:,:1];parts['wristVisible']=mask&~cover[:,:,:1]
 for v in [5,8,11,14,17]:parts['panelFrames'+str(v)]=mask&(duration[:,None,None]==v)
 parts['early']=mask&(age[:,None,None]<=5);parts['mid']=mask&(age[:,None,None]>=6)&(age[:,None,None]<=10);parts['late']=mask&(age[:,None,None]>10)
 parts['brush']=mask&(np.arange(len(mask))[:,None,None]<720)
 parts['four']=mask&(np.arange(len(mask))[:,None,None]>=720)
 stats={}
 for name,path in [('old',base),('old_map',base),('display',d/'Tracked')]:
  y,v,obs,ok,conf,data=read(path/'fusion.npz')
  if name=='old_map':y=map_joints(y,np.load(R/'Assets/align.npz')['weights'])
  err=1000*norm((y-y[:,:,:1])-(p-p[:,:,:1]))[:,:,tips]
  for k,m in parts.items():
   n=int(m.sum());direct=m&obs[...,None];filled=m&~obs[...,None]&ok[...,None];all_ok=m&ok[...,None]
   active=err[all_ok]
   def pct(z):return round(float(z.sum())/n*100,3) if n else None
   stats.setdefault(k,{})[name]=dict(count=n,bursts=int(len(np.unique(burst[m.any((1,2))]))),direct=int(direct.sum()),filled=int(filled.sum()),miss=int(n-all_ok.sum()),hitsDirect=int((direct&(err<20)).sum()),hitsEstimated=int((filled&(err<20)).sum()),hitsTotal=int((all_ok&(err<20)).sum()),withCandidatePercent=pct(direct&(err<20)),completedPercent=pct(all_ok&(err<20)),medianMm=round(float(np.median(active)),3)if len(active)else None)
 assert stats['all']['display']['hitsTotal']==json.loads((q/'final_mask_test.json').read_text())['final']['covered']['hitsTotal']
 (q/'digits.json').write_text(json.dumps(stats,indent=1))
 with (q/'digits.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['group','version',*stats['all']['old'].keys()])
  for k,z in stats.items():
   for key,vals in z.items():w.writerow([k,key,*vals.values()])
   x=z['display']
   print(k,x['count'],x['bursts'],z['old']['completedPercent'],x['withCandidatePercent'],x['completedPercent'],x['hitsTotal'],flush=True)
 return stats
if __name__=='__main__':measure()