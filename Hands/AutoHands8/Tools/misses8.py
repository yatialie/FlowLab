"""Review individual false positives and negatives using only exported audit tables. No inference imports."""
import json,cv2,numpy as np,csv
from pathlib import Path
from stages import R
def make(src,base,label,frames,sides,freq):
 cap=cv2.VideoCapture(str(src));images=[];d=[dict(np.load(base/name)) for name in ['initial.npz','raw.npz','observations.npz','Calibrated/fusion.npz']]
 z=dict(np.load(base/'supplemental.npz'));fps=float(d[0]['fps'])
 for i,ref in zip(frames,sides):
  cap.set(1,i);ok,img=cap.read();assert ok
  span=np.r_[max(0,i-round(fps*.36)):min(i+round(fps*.36),len(d[0]['obs']))]
  old=[]
  for pass0 in d:old.append(str(pass0['obs'][span].sum(0).tolist()))
  ii=np.isin(z['frame'],span)
  extra=[round(z['score'][ii&(z['side']==s)].max(initial=0).item(),2) for s in range(2)]
  print(i,ref,'|',' '.join(old),extra)
  thumb=cv2.resize(img,(512,288),interpolation=cv2.INTER_AREA)
  tag0=thumb.copy();tag0[:34]=(34,28,26);cv2.putText(tag0,str(i)+'   ref '+str(ref)+'   predicted '+str((d[-1]['valid'][i]).sum()),(8,23),0,.62,(100,220,254),2,cv2.LINE_AA)
  images.append(tag0)
 while len(images)%3:images.append(np.zeros_like(images[0]))
 cap.release()
 cv2.imwrite(str(R/'Review'/('miss'+label+'.jpg')),np.vstack([np.column_stack(images[j:j+3]) for j in range(0,len(images),3)]))
def go():
 with (R/'Check/Campaign-count.csv').open(encoding='utf-8-sig')as f:rows=[r for r in csv.DictReader(f) if r['source_count']!='X'and r['source_count']!=r['new']]
 make(R/'Data/Campaign.mp4',R/'Full/Campaign','Campaign',[int(x['frame'])for x in rows],[x['source_count']for x in rows],60.)
 ref=np.array([-1 if x=='X'else int(x)for x in json.loads((R/'General/assessment.json').read_text())['visible'].split()])
 d=np.load(R/'General/Inference/extended-audit.npz')
 i=np.arange(25,2400,50)
 m=((d['valid']&~d['withheld'])[i].sum(1)!=ref)&(ref>=0)
 make(R/'General/Specificity.mp4',R/'General/Inference','Other',i[m],ref[m],20.)
if __name__=='__main__':go()
