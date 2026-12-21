"""Resolve each player hand at most once in the pre-labelled source-only sample. No model is fit."""
from pathlib import Path
import numpy as np,json,sys,csv,itertools
from stages import R
from record import sha
from scipy.optimize import linear_sum_assignment
def measure_points(dots,pixels,active,size,radius):
 # Match by the third nearest predicted landmark, among those actually inside the viewport.
 if not dots:return {}
 xy=np.asarray(dots).reshape(-1,2)
 rows=np.where(active)[0];cost=np.full((len(xy),len(rows)),1.e6)
 for j,h in enumerate(rows):
  projected=pixels[h]*np.array([448.,252.])/size
  visible=projected[((projected>=0)&(projected<[448,252])).all(-1)]
  if len(visible)<3:continue
  distance=np.linalg.norm(xy[:,None]-visible[None],axis=-1)
  cost[:,j]=np.partition(distance,2,axis=-1)[:,2]/np.linalg.norm([448,252])
 # Lexicographic objective: most explained hands, then lowest residual.
 ii,jj=linear_sum_assignment(np.where(cost<=radius,cost,5.))
 return {int(a):(int(rows[b]),round(float(cost[a,b]),5))for a,b in zip(ii,jj)if cost[a,b]<=radius}
def run():
 q=R/'Check';plan=json.loads((q/'location-plan.json').read_text())
 points=(R/'Bench/visible_samples.json');assert sha(points)==plan['labels']
 raw=json.loads(points.read_text(encoding='utf8'))
 ids=json.loads((R/'Bench/Campaign-ids.json').read_text(encoding='utf8'))
 root=R/'Full/Campaign';src=dict(np.load(root/'observations.npz'))
 out=Path((R/'Release.txt').read_text(encoding='utf8').strip())/'Cases/Campaign'
 hands=dict(np.load(out/'Hands.npz'));rig=np.load(out/'RigTargets.npz')
 n=sum(len(x or [])//2 for x in raw);assert n==74
 test={'initialImage':(src['uv'],src['valid']),'finalTracking':(hands['uv'],hands['valid']),'rig':(rig['pixels'],hands['valid'])};rows=[];total={}
 for name,(p,ok) in test.items():
  item={}
  for radius in (.05,float(plan['radius']),.12):
   nb=complete=display=correct=estimated=0
   for i,(dots,frame)in enumerate(zip(raw,ids)):
    if not dots:continue
    seen=measure_points(dots,p[frame],ok[frame],hands['size'],radius)
    nb+=len(seen);display+=int(ok[frame].sum());complete+=int(len(seen)==len(dots)//2)
    correct+=int(len(seen)==len(dots)//2==int(ok[frame].sum()))
    if name=='rig' and radius==plan['radius']:
     for j,(x,y) in enumerate(np.asarray(dots).reshape(-1,2)):
      h,dist=seen.get(j,(-1,''))
      pred=bool(h>=0 and not hands['obs'][frame,h])
      estimated+=int(pred)
      rows.append([i+1,frame,frame/60,j,x,y,'LR'[h] if h>=0 else '',dist,int(h>=0),int(pred)])
   item[str(radius)]=dict(points=n,within=nb,fraction=round(100*nb/n,2),handFramesDisplayed=display,allPointsMatchedFrames=complete,countAndLocationMatched=correct)
   if name=='rig' and radius==plan['radius']:item[str(radius)]['estimatedMatches']=estimated
  total[name]=item
 (q/'screen_coverage.json').write_text(json.dumps(total,indent=2))
 with (q/'screen_coverage.csv').open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerow('id frame seconds targetIndex markerX markerY matchedSide radiusProportion nearby inferred'.split());w.writerows(rows)
 print(total)
if __name__=='__main__':run()