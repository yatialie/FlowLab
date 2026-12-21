"""Offline evaluation only. Inspect errors throughout time, never use them to re-estimate a pose."""
from aggregate import *
from publish import OUT
from scipy.ndimage import maximum_filter1d
import warnings
def analyze(k):
 method='guarded' if k in TEST else 'fusion'
 a=pool(k,method);vt=a['vt'];tip=a['tip'];n=len(vt)
 available=vt&np.isfinite(tip);count=available.sum((1,2));hits=((tip<20.)&vt).sum((1,2))
 with warnings.catch_warnings():
  warnings.simplefilter('ignore',RuntimeWarning)
  err=np.nanmedian(np.where(vt,tip,np.nan),axis=(1,2))
  peak=np.nanmax(np.where(vt,tip,np.nan),axis=(1,2))
  wrist=np.nanmedian(np.where(a['wh'],a['wrist3'],np.nan),axis=1)
 # Require several high-confidence tips to avoid grading a whole frame from a lone visible finger.
 strength=np.where(count>=3,np.nan_to_num(err,nan=-1.),-1)
 picks=np.where((strength>=20)&(maximum_filter1d(strength,size=143)==strength))[0]
 picks=sorted(picks[np.argsort(-strength[picks])[:6]])
 page=dict(frameStats=np.c_[count,np.rint(np.nan_to_num(err,nan=-1)),np.rint(np.nan_to_num(peak,nan=-1))].astype(int).tolist(),
           checks=[[int(i),round(float(err[i]),1),int(count[i])] for i in picks])
 rows=[]
 for start in range(0,n,300):
  end=min(start+300,n);tt=np.s_[start:end]
  valid=int(vt[tt].sum());v=tip[tt][vt[tt]];v=v[np.isfinite(v)]
  rows.append([k,start,end,round(start/30,3),round(end/30,3),valid,int(count[tt].sum()),round(100*hits[tt].sum()/valid,2) if valid else '',round(float(np.median(v)),3) if len(v) else '',round(float(np.percentile(v,95)),2) if len(v) else ''])
 groups=np.array_split(np.arange(n),3)
 thirds=[(round(float(np.nanmedian(tip[g][vt[g]])),1),int(vt[g].sum())) for g in groups]
 with (ROOT/'Check'/(k+'-errors.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f);writer.writerow(['frame','observed_tips_with_ref','reference_tips','tip_median_mm','tip_max_mm','wrist_median_mm','tip_hits20'])
  def num(x):return round(float(x),3) if np.isfinite(x) else ''
  for i in range(n):writer.writerow([i,count[i],int(vt[i].sum()),num(err[i]),num(peak[i]),num(wrist[i]),hits[i]])
 print(k,thirds,page['checks'][:2])
 return rows,page,thirds
if __name__=='__main__':
 rows=[];series={};stages={}
 for key in TEST+DEV+['Cases']:
  items,page,grp=analyze(key);rows+=items;series[key]=page;stages[key]=grp
  out=OUT/'Checks'/(key+'-errors.csv')
  out.write_bytes((ROOT/'Check'/out.name).read_bytes())
 (ROOT/'Check/per_frame.json').write_text(json.dumps(series,separators=(',',':')))
 (ROOT/'Check/thirds.json').write_text(json.dumps(stages))
 with (OUT/'Checks/TimeBlocks.csv').open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.writer(f);wr.writerow(['case','start','end_exclusive','start_s','end_s','eligible_tips','measured_tips','PCK20_pct','P50_mm','P95_mm']);wr.writerows(rows)