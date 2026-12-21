"""Synthetic detection dropouts. These tests do not contribute to the natural video scores."""
from pathlib import Path
import numpy as np,json,tempfile,sys
from fusion import fuse,R
from stream import pack
def main():
 n=72;summary={}
 with tempfile.TemporaryDirectory(dir=R/'Check') as td:
  p=Path(td)
  for tag in ['ahead','return']:
   d=dict(np.load(R/'Runs/Tiles'/(tag+'.npz')));f=d['frame'];side=d['side']
   short=(f>=4)&(f<8);long=(f>=18)&(f<29);edge=(f>=36)&(f<39);one=(f>=51)&(f<56)
   keep=(f<n)&(side==0)&~short&~long&~edge
   if tag=='ahead':keep&=~one
   for k in list(d):
    a=d[k]
    if a.ndim and len(a)==len(f):d[k]=a[keep]
   d['n']=n
   np.savez(p/(tag+'.npz'),**d)
  np.savez(p/'cuts.npz',key=json.loads(str(d['config']))['sha'],cuts=np.arange(n)==37)
  a=fuse(None,p)
  ok=a['valid'];o=a['obs']
  assert np.all(~ok[:,1]) and not o[:,1].any(),'fabricated second hand'
  assert np.all(ok[4:8,0]) and not o[4:8,0].any(),'short recovery'
  assert np.all(~ok[18:29,0]) and np.all(~ok[36:39,0]),'bridged across a cut or a long dropout'
  assert np.all(o[51:56,0]) and np.all(a['source'][51:56,0]==2),'reverse-only recovery not counted'
  assert np.isnan(a['touch'][~o]).all(),'interpolated contact is not evidence'
  a['valid'][:]=False;a['obs'][:]=False
  summary['absent_right_hand_frames']=72
  summary['gap_4_frames']='interpolated, not detected'
  summary['gap_11_frames']='not filled'
  summary['cut_3_frames']='not filled'
  summary['reverse_only_5_frames']='recovered'
  summary['no_contact_in_inferred_frames']=True
  print('Temporal rules passed')
  from sleeve import compute
  from solve import run
  from separate import main as retarget
  from subcheck import main as subtest
  np.savez(p/'edges.npz',id=json.loads(str(d['config']))['sha'],ev=np.zeros((n,2,56)))
  compute(None,p);run(p,'motion',steps=48,block=72);retarget(p)
  subtest(p/'play.npz',2)
  pack(dict(np.load(p/'play.npz')),p/'Gap.ahp')
  assert (p/'Gap.ahp').stat().st_size==32*67+n*(4+28*66)
  summary['skeleton_export_frames']=n
  summary['proof']='synthetic masking of the first 72 frames of the development sequence, detector outputs only'
  print('Retarget and binary format passed')
 (R/'Check/TemporalTests.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':main()