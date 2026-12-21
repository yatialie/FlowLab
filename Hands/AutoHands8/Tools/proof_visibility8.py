"""Verify the post-screening rule against the frozen AHP file itself.
Frame flags and hidden parking transforms may differ; all surviving actors must match exactly.
"""
from reel8 import *
from identity8 import evaluate
from freeze8 import verify
import struct,sys,csv
def read_binary(file):
 with file.open('rb')as f:
  signature,version,n,bones,fps,fov,aspect,_=struct.unpack('<4siiiffff',f.read(32))
  assert signature==b'AHP1'and bones==66
  ids=f.read(32*bones)
  raw=np.fromfile(f,dtype='<f4').reshape(n,1+bones*7)
 return raw[:,1:].reshape(n,2,33,7),ids
def test():
 verify();lock=get(R/'Check/identity_lock.json')
 assert lock['algorithm']==sha(R/'Tools/identity8.py')
 assert lock['time']<get(R/'Check/identity_predicted.json')['completed']
 assert get(R/'Check/identity_predicted.json')['counts']==sha(R/'General/assessment.json')
 summary={}
 for k in ('Arcade','Lab','Repeated','Campaign'):
  root=R/('Runs' if k=='Repeated' else'Full')/k
  f=dict(np.load(root/'Calibrated/fusion.npz'));v0=dict(np.load(root/'observations.npz'))
  rm,cases=evaluate(f,v0)
  assert not np.any(rm&v0['valid'])
  if k!='Campaign':assert not rm.any()
  row=dict(withheld=int(rm.sum()),episodes=sum(x['duplicate'] for x in cases))
  if k=='Campaign':
   p=T/k;old=Q/'Initial';a,ids=read_binary(old/'FirstPass.ahp');b,ids2=read_binary(p/(k+'.ahp'))
   assert a.shape==b.shape and ids==ids2
   obs=np.load(old/'Hands.npz');alt=np.load(p/'Hands.npz')
   assert np.array_equal(obs['valid']&~rm,alt['valid'])and np.array_equal(obs['obs']&~rm,alt['obs'])
   active=alt['valid'][:,::-1]
   assert not np.any((a!=b).any((2,3))&~rm[:,::-1])
   assert np.array_equal(a[active],b[active])
   assert int((a!=b).any((2,3)).sum())==int(rm.sum())
   assert np.array_equal(obs['valid'].any(1),alt['valid'].any(1))
   mat=get(R/'Check/campaign-release.json')
   assert mat['clip']==sha(p/'Campaign.ahp') and mat['initial']==sha(old/'FirstPass.ahp')
   row.update(retained=int(active.sum()),unchangedLocalBoneTransforms=int(33*active.sum()),difference=0,lostLastVisibleHand=0,initial=mat['initial'],current=mat['clip'])
  summary[k]=row
 print('POSE VISIBILITY VERIFIED',summary)
 (Q/'Visibility.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':test()