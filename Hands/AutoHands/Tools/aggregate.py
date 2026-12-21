"""Post-solve only. Compare all variants on the same fixed RGB-frame-indexed reference masks.
No best alignment, camera correction or temporal search is performed here."""
from score import *
from batch import check_seal,model,signature
from joints import map_joints,features
from fusion import unit
import csv
DEV=['Tiles','Staple'];TEST=['Zip','Desk','Braid','Domino']
VAR=['base','camera','ahead','fusion','aligned']
def load_arrays(case,det):
 file=ROOT/'Runs'/case/(det+'.npz')
 T,U,O,V,S,d=read(file)
 return T,U,O,V,S,d
def pool(case,method,threshold=.5):
 T,U,observed,has,S,d=load_arrays(case,method)
 P,UV,C,K=target(ROOT/'Bench'/(case+'.hdf5'))
 assert T.shape==P.shape
 width,height=d['size']
 valid=(C>=threshold)&(P[...,2]>.05)&(UV[...,0]>=0)&(UV[...,1]>=0)&(UV[...,0]<width)&(UV[...,1]<height)&np.isfinite(P).all(-1)
 wh=valid[:,:,0]&(valid.sum(-1)>=8)
 vt=valid[:,:,tips]&wh[...,None];lab=wh&observed
 T[~observed]=np.nan;U[~observed]=np.nan
 L=T-T[:,:,:1];r=P-P[:,:,:1]
 local=norm(L-r)*1000
 wrist3=norm(T[:,:,0]-P[:,:,0])*1000
 wr=norm(U[:,:,0]-UV[:,:,0]);alt=norm(U[:,:,0]-UV[:,::-1,0])
 other=lab&wh[:,::-1]&(alt+.05*width<wr)&(alt<.06*width)
 tip=local[:,:,tips];pix=norm(U-UV)[:,:,tips]
 gapt=norm(T[:,:,4]-T[:,:,8])*1000;gapr=norm(P[:,:,4]-P[:,:,8])*1000
 grip=vt[:,:,0]&vt[:,:,1]
 pred=(gapt<=30)&observed;ref=gapr<=30
 # Differentiated fingertip positions are relative to the wrist, compared to the reference derivatives.
 err=L[:,:,tips]-r[:,:,tips]
 acceleration=norm(np.diff(err,n=2,axis=0))*1000
 vv=vt[2:]&vt[1:-1]&vt[:-2]
 # Physical direction of MCP to tip, independent of bone length.
 dirs=unit(T[:,:,tips]-T[:,:,tips-3]);rdirs=unit(P[:,:,tips]-P[:,:,tips-3])
 angle=np.rad2deg(np.arccos((dirs*rdirs).sum(-1).clip(-1,1)))
 useDir=vt&valid[:,:,tips-3]
 # A projection is diagnostic: the device image is synthesized and not an exact pinhole camera.
 gap_ok=grip&observed
 sep=abs(norm(T[:,0,0]-T[:,1,0])-norm(P[:,0,0]-P[:,1,0]))*1000
 triples=np.stack([norm(np.diff(T[:,:,1:].reshape(len(T),2,5,4,3),axis=3))],0)
 return dict(wh=wh,det=lab,near=lab&(wr<.05*width),switch=other,vt=vt,tip=tip,px=pix,absolute=norm(T-P)[:,:,tips]*1000,
  wrist3=wrist3,wr=wr,grip=grip,pred=pred,ref=ref,gap=abs(gapt-gapr),angle=angle,useDir=useDir,span=sep,acc=acceleration,vv=vv)
def merge(data):
 a={k:np.concatenate([d[k]for d in data]) for k in data[0]}
 vt=a['vt'];v=a['wh'];den=vt.sum()
 def share(a,b):return round(float(a/b)*100,3) if b else None
 rel=a['tip'];tip=rel[vt]
 def mm(x):
  s=stats(x)
  return {k:round(float(v),3) if k!='n' and v is not None else v for k,v in s.items()}
 fingers=[]
 for j,part in enumerate(['Thumb','Index','Middle','Ring','Little']):
  ft=rel[:,:,j][vt[:,:,j]]
  fingers.append(dict(name=part,eligible=len(ft),within20=share((ft<20.).sum(),len(ft)),mm=mm(ft)))
 g=a['grip'];t=a['ref'];p=a['pred']
 tp=int((g&p&t).sum());fp=int((g&p&~t).sum());fn=int((g&~p&t).sum())
 return dict(totalFrames=len(v),validHands=int(v.sum()),missingOrOutsideRef=int((~v).sum()),validTips=int(den),measuredTips=int(np.isfinite(tip).sum()),
  tipHits20=int((tip<20.).sum()),tip20=share((tip<20.).sum(),den),tip30=share((tip<30.).sum(),den),tip50=share((tip<50.).sum(),den),
  covered=int(a['det'].sum()),localized=int(a['near'].sum()),observedPct=share(a['det'].sum(),v.sum()),localizedPct=share(a['near'].sum(),v.sum()),
  switchCandidates=int(a['switch'].sum()),tipLocalMm=mm(tip),tipAbsoluteMm=mm(a['absolute'][vt]),tipPx=mm(a['px'][vt]),
  wristPx=mm(a['wr'][v]),wrist3Mm=mm(a['wrist3'][v]),velocityChangeMmPerFrameSq=mm(a['acc'][a['vv']]),
  gapMm=mm(a['gap'][g]),wristSeparationErrorMm=mm(a['span'][v.all(1)]),directionDegrees=mm(a['angle'][a['useDir']]),
  pinch=dict(eligible=int(g.sum()),tp=tp,fp=fp,fn=fn,precision=share(tp,tp+fp),recall=share(tp,tp+fn),f1=share(2*tp,2*tp+fp+fn)),
  macro20=round(float(np.mean([f['within20']for f in fingers if f['within20'] is not None])),3),byTip=fingers)
def score_all(keys,production=False):
 if production:
  assert TEST==keys
  assert model()==json.loads((ROOT/'Check/geometry.json').read_text())['files']
  for n in keys:
   check_seal(n);d=ROOT/'Runs'/n
   render=json.loads((d/'render_state.json').read_text())
   assert render['software']==signature(ROOT/'Check/geometry.json')
   assert all(signature(d/'Export'/k)==v for k,v in render['outputs'].items())
 report={};lines=[['case','output','frames','reference_hands','observed_percent','wrist_under_5pct_width_percent','possible_identity_errors','eligible_fingertips','PCK20_pct','PCK30_pct','median_tip_mm_wrist_relative','p95_tip_mm_wrist_relative','median_fingertips_px','median_pinch_mm','median_wrist_3d_mm','median_accel_error_mm_frame2','equal_finger_mean_pct','pinch_F1_pct']]
 for method in VAR:
  ds=[pool(k,method) for k in keys]
  for key,arr in [(k,[d]) for k,d in zip(keys,ds)]+[('Total',ds)]:
   p=merge(arr)
   report.setdefault(key,{})[method]=p
   lines.append([key,method,p['totalFrames'],p['validHands'],p['observedPct'],p['localizedPct'],p['switchCandidates'],p['validTips'],p['tip20'],p['tip30'],p['tipLocalMm']['median'],p['tipLocalMm']['p95'],p['tipPx']['median'],p['gapMm']['median'],p['wrist3Mm']['median'],p['velocityChangeMmPerFrameSq']['median'],p['macro20'],p['pinch']['f1']])
   print(key,method,p['observedPct'],p['tip20'],p['tipLocalMm']['median'],p['tipLocalMm']['p95'],p['pinch']['f1'])
  if method=='fusion':
   # Keep native residuals to let researchers find true outliers without changing the tested tracks.
   for name,a in zip(keys,ds):
    d=ROOT/'Runs'/name
    risk=np.load(d/'timeline.npz')['risk']
    anybad=((a['tip']>=30)&a['vt']).any((1,2));labeled=a['vt'].any((1,2))
    flagged=risk>=.5
    def risk_rate(sel):
     den=(sel&labeled).sum()
     return round(float((anybad&sel&labeled).sum())/den*100,2) if den>0 else None
    report[name]['reviewAudit']={'labeled':int(labeled.sum()),'flagged':int((flagged&labeled).sum()),'framesWithTip30':int(anybad.sum()),'flaggedWithTip30':int((flagged&anybad).sum()),'flaggedOutlierPct':risk_rate(flagged),'otherOutlierPct':risk_rate(~flagged)}
    np.savez_compressed(ROOT/'Check'/(name+'-reference.npz'),**a)
 tag='Held' if production else 'Development'
 (ROOT/'Check'/(tag+'.json')).write_text(json.dumps(report,indent=2))
 with (ROOT/'Check'/(tag+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(lines)
if __name__=='__main__':
 if len(sys.argv)>1 and sys.argv[1]=='held':score_all(TEST,True)
 else:score_all(DEV)
