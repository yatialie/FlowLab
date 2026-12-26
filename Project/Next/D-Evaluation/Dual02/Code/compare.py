"""Tables for the local report. No output goes into the fit."""
from geometry import *
import csv
views=['B0','B1','B2']
def diff(a,b,mask):
 h1=a['hit'];h2=b['hit']
 return dict(n=int(mask.sum()),a=int(h1[mask].sum()),b=int(h2[mask].sum()),gain=int((~h1&h2&mask).sum()),loss=int((h1&~h2&mask).sum()),net=int(h2[mask].sum()-h1[mask].sum()))
def compare(a,b):
 valid=a['valid']&b['valid']
 m=a['inside'];occ=a['occ'];allm=np.ones_like(m)
 out={tag:diff(a,b,mask)for tag,mask in dict(all=allm,clear=m&~occ,occ=occ,out=~m,clearB=occ&b['clearB'],blind=occ&~b['clearB'],shared=allm&valid[...,None],left=allm&np.array([[True],[False]]),right=allm&np.array([[False],[True]])).items()}
 for name,x in [('a',a),('b',b)]:
  z=x['wrist'][valid]
  out[name]=dict(n=int(valid.sum()),median=float(np.median(z)),p90=float(np.percentile(z,90)),depth=float(np.median(abs(x['wristXYZ'][valid,2]))),bend=float(x['hinge'][valid].mean()),all10=int(x['hit'].all((1,2)).sum()),fingers=x['hit'].sum(0).tolist(),states=[int(x['obs'].sum()),int((x['valid']&~x['obs']).sum()),int((~x['valid']).sum())])
 return out
def cases(a,b):
 count=b['hit'].sum((1,2)).astype(int)
 delta=count-a['hit'].sum((1,2))
 spans={}
 for j,s in enumerate(['L','R']):
  h=b['hit'][:,j].sum(1)
  spans[s]={'none':span(h==0),'atMostOne':span(h<=1),'worst12':[int(np.convolve(h,np.ones(12),'valid').argmin()),int(np.convolve(h,np.ones(12),'valid').min())]}
  for i,d in enumerate(['thumb','index','middle','ring','little']):spans[s+d]=span(~b['hit'][:,j,i])
 return dict(firstBest=int(delta.argmax()),firstWorst=int(delta.argmin()),peakGain=int(delta.max()),peakLoss=int(delta.min()),zero=int((count==0).sum()),spans=spans)
def merged(items):return {key:np.concatenate([r[key]for r in items])for key in items[0]}
def runall():
 results={};prior={};data={}
 for view in views:
  path=D.parent/view/'Checks'
  data[view]={k:{mode:dict(np.load(path/(k+'-'+mode+'.npz')))for mode in ['Single','OnlyB','Dual']}for k in M}
  data[view]['All']={mode:merged([data[view][k][mode]for k in M]) for mode in ['Single','OnlyB','Dual']}
  for k in M:
   d=data[view][k]
   for mode in ['Single','Dual'] if view=='B0' else ['Single']:
    archived=np.load(D.parent.parent/'NightShift-Dual01/Checks'/(k+'-'+mode+'.npz'))
    assert np.array_equal(d[mode]['hit'],archived['hit'])
   assert load(path/(k+'-capture.json'))['sameSkeletonBytes']
   assert sha(J.parent/view/(k+'-A')/'rays.npz')==sha(J.parent/'B0'/(k+'-A')/'rays.npz')
  results[view]={}
  for k,d in data[view].items():
   a,b,c=d['Single'],d['OnlyB'],d['Dual']
   base=data['B0'][k]['Dual']
   r=dict(dual=compare(a,c),side=compare(a,b),vsB0=compare(base,c))
   if k!='All':r['fail']=cases(a,c)
   results[view][k]=r
   print(view,k,'A/B/AB',*[int(o['hit'].sum())for o in (a,b,c)],'R-index',c['hit'][:,1,1].sum(),'occ',r['dual']['occ']['b'],'all10',r['dual']['b']['all10'],'fail',r.get('fail',{}).get('firstWorst'))
 save(D.parent/'Checks/comparison.json',results)
 with (D.parent/'Checks/paired.csv').open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.writer(f);wr.writerow('view,clip,frame,hand,digit,group,clearB,Ahit,Bhit,ABhit,A_error_mm,B_error_mm,AB_error_mm,observedA,observedB,AB_active'.split(','))
  for view in views:
   for k in M:
    g=data[view][k]
    a,b,c=g['Single'],g['OnlyB'],g['Dual']
    for t,h,d in np.ndindex(c['hit'].shape):
     idx=(t,h,d)
     wr.writerow([view,k,t,'LR'[h],['thumb','index','middle','ring','little'][d],'outside' if not a['inside'][idx] else 'blocked' if a['occ'][idx] else 'clear',int(c['clearB'][idx]),*[int(z['hit'][idx])for z in (a,b,c)],*[round(z['tip'][idx],5) if z['valid'][t,h]else '' for z in (a,b,c)],int(c['A'][t,h]),int(c['B'][t,h]),int(c['valid'][t,h])])
if __name__=='__main__':runall()
