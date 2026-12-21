"""General after-export inspection for an arbitrary input clip. No inference dependencies on benchmark labels."""
from pathlib import Path
import numpy as np,csv,json,sys
from surface_report8 import outliers
from fusion import intervals,runs
from record import sha
def inspect(work,dest):
 work=Path(work);dest=Path(dest);summary=json.loads((dest/'summary.json').read_text())
 risk=outliers(work,'',dest/'joint_changes.csv')
 f=dict(np.load(dest/'Hands.npz'));obs=f['obs'];valid=f['valid'];est=valid&~obs;fps=float(f['fps'])
 restored=f['occlusion'];alarm=f['review'];cuts=f['cuts']
 events=[];per=[]
 for h in (0,1):
  item={}
  for note,mask in [('direct',obs[:,h]),('obscured',restored[:,h]),('flow',f['optical'][:,h]),('reacquired',f['supplemental'][:,h]),('estimate',est[:,h]),('noTrack',~valid[:,h])]:
   spans=intervals(mask,cuts);maxn=max([j-i for i,j in spans]+[0])
   item[note]=dict(frames=int(mask.sum()),spans=len(spans),longestS=round(maxn/fps,4))
   if note in ('obscured','flow','reacquired','noTrack'):
    for i,j in spans:events.append([i,j,round(i/fps,4),round(j/fps,4),'LR'[h],note,round(float(alarm[i:j].max()),3)])
  per.append(item)
 summary0=dict(sourceFrames=len(obs),fps=fps,profile=summary['profile'],measurements=sha(dest/'Hands.npz'),rig=sha(dest/'RigTargets.npz'),angular=risk,perHandLeftRight=per,actorOnly='Numbers describe observed or estimated tracks, not accuracy. Empty frames include genuine absence.',applicable='Review peaks in the normal-speed recording and the source. A real rapid motion can also be flagged.')
 (dest/'automatic_review.json').write_text(json.dumps(summary0,indent=2))
 with (dest/'track_spans.csv').open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f);w.writerow('begin end_exclusive start_s end_s hand kind risk'.split());w.writerows(sorted(events))
 print('REVIEW DATA',dest.name,'angular peaks',len(risk['peaks']),'timeline spans',len(events),flush=True)
 return summary0
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('input');parser.add_argument('output');args=parser.parse_args()
 inspect(args.input,args.output)