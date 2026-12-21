"""Post-hoc side-independent hand-count audit. The RGB scorer never imports this module."""
from pathlib import Path
import json,csv,sys,numpy as np
from stages import R
V=R.parent/'AutoHandsNext'
def reference(k):
 base=V/'Bench' if k in ('Arcade','Lab')else R/'Bench'
 g=json.loads((base/'game_audit.json').read_text(encoding='utf8'))
 times=json.loads((base/(k+'-ids.json')).read_text(encoding='utf8'));labels=g[k].split()
 return [(i,int(v)if v!='X' else -1)for i,v in zip(times,labels)]
def profile(k,alt,write=False):
 p=R/'Runs'/k
 if Path(alt).is_absolute() or not (p/'observations.npz').exists():p=R/'Full'/k
 truth=reference(k)
 q=dict(np.load(p/'observations.npz'));v=q['valid'];w=dict(np.load(p/alt))
 idx=np.array([i for i,h in truth]);gt=np.array([h for i,h in truth])
 obs=w['obs'];ok=w['valid']
 def tally(a):
  num=a[idx].sum(-1);n=(gt>=0)
  return dict(frames=len(a),either=int(a.any(-1).sum()),both=int(a.all(-1).sum()),singleHandFrames=int(a.sum()),eligible=int(n.sum()),matches=int(((num==gt)&n).sum()),under=int(((num<gt)&n).sum()),over=int(((num>gt)&n).sum()),atLeastOneVisible=int((gt>0).sum()),matchIfVisible=int(((num==gt)&(gt>0)).sum()),matchTwo=int(((num==2)&(gt==2)).sum()),expectedTwo=int((gt==2).sum()),emptyOK=int(((num==0)&(gt==0)).sum()),emptyTotal=int((gt==0).sum()))
 old=tally(v);new=tally(ok)
 print(k,alt,old['either'],'->',new['either'],'appear',int((ok&~v).sum()),'lost',int((v&~ok).sum()),'match',old['matches'],'->',new['matches'],'under',new['under'],'over',new['over'],'visible',new['matchIfVisible'],new['atLeastOneVisible'],flush=True)
 result=dict(v7=old,v8=new,direct=tally(obs))
 if write:
  with (R/'Check'/(k+'-count.csv')).open('w',encoding='utf-8-sig',newline='')as f:
   c=csv.writer(f);c.writerow(['frame','seconds','source_count','prior','new','new_direct','left','right'])
   for frame,num in truth:c.writerow([frame,round(frame/float(w['fps']),4),num if num>=0 else 'X',int(v[frame].sum()),int(ok[frame].sum()),int(obs[frame].sum()),int(ok[frame,0]),int(ok[frame,1])])
  (R/'Check'/(k+'-count.json')).write_text(json.dumps(result,indent=2))
 return result
if __name__=='__main__':profile(sys.argv[1],sys.argv[2],'save' in sys.argv)