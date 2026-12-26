"""Record every UE5.9 game frame with visible mesh, then compare the readback to the mapped stream."""
from dual import *
def play(k,mode):
 key=k+'-'+mode;track=T/(key+'.src')
 plan=load(E/'lock.json')
 assert sha(track)==plan['tracks'][k][mode]['src'] and sha(DLL)==plan['UE']
 n,names=stream_header(track)
 out=capture(mode+k,track,0,1920,False)
 measured=readback(out/'poses.bin',names)
 if mode=='Mono':
  earlier=BASE/'Cases'/(k+'110')/'rebound.bin'
  assert sha(earlier)==plan['tracks'][k][mode]['original']['file']
  assert sha(out/'poses.bin')==sha(earlier)
  peak=angle=0.
 else:
  expected=np.load(Q/(key+'-mapped.npz'))
  want=[names.index(name+'_'+s)for s in ('l','r')for name in ['hand']+[d+'_0'+str(i) for d in ('thumb','index','middle','ring','pinky') for i in (1,2,3)]]
  p=measured[:,want,:3];r=Rot.from_quat(measured[:,want,3:].reshape(-1,4)).as_matrix().reshape(n,32,3,3)
  peak=float(10*np.linalg.norm(p-expected['p'][:,want],axis=-1).max())
  angle=float(np.degrees(Rot.from_matrix((r.swapaxes(-1,-2)@expected['r'][:,want]).reshape(-1,3,3)).magnitude()).max())
  assert peak<.01 and angle<.01
 case=D/'Cases'/key;case.mkdir(exist_ok=True)
 for p in [track,out/'poses.bin',out/'verified.json']:shutil.copy2(p,case/p.name)
 save(E/(key+'-ue.json'),dict(checkpoint=sha(E/'lock.json'),peakMm=peak,peakDeg=angle,identicalWith82=mode=='Mono',ue=load(out/'verified.json')))
 print('READBACK',key,n,peak,angle,flush=True)
if __name__=='__main__':
 for mode in sys.argv[1:] or ['Dual','Mono','Single']:
  for k in M:play(k,mode)
