"""Rebind the same selected, segmented hand with and without palm correction; render every input sample once."""
from dual import *
sys.path.insert(0,str(L/'Scripts'))
from bind import rebind
from joints_eval import joints
def realplay(k):
 folder=D/'Cases'/k;output=np.load(folder/'hand.npz')
 baseline=np.load(J/(k+'-A-fit')/'solution.npz')
 corrected=np.load(J/(k+'-A-palm.npz'))
 tracks=[];n=len(output['valid']);record={}
 for mode,src in [('Mono',baseline),('Palm',corrected)]:
  key=k+'-'+mode
  dst=J/key;dst.mkdir(exist_ok=True)
  f=dst/'solution.npz'
  np.savez_compressed(f,xyz=src['xyz'],valid=output['valid'])
  save(dst/'receipt.json',dict(solution=sha(f),input=sha(folder/'hand.npz')))
  track=rebind(k,mode)
  _,names=stream_header(track);raw=track.read_bytes()
  start=20+32*len(names);step=28*(len(names)+1);header=raw[:start]
  tracks.append(raw[start:start+step]*12+raw[start:]+raw[-step:]*2)
  record[mode]=dict(offset=0 if not record else n+14,track=sha(track),source=sha(f))
 seq=T/(k+'-Comparison.src')
 seq.write_bytes(header[:4]+struct.pack('<i',2*(n+14))+header[8:]+b''.join(tracks))
 plan=dict(total=2*(n+14),seq=sha(seq),hand=sha(folder/'hand.npz'),build=sha(DLL),tracks=record,script=sha(Path(__file__)))
 save(E/(k+'-comparison-lock.json'),plan)
 root=capture(k+'-Comparison',seq,None,0,1920,False,load(I/(k+'.json'))['estimatedHFOV']['A'])
 block=np.fromfile(root/'poses.bin',dtype=[('frame','<i4'),('poses','<f4',(len(names),7))])
 assert len(block)==2*(n+14)
 summary={}
 for method,data in [('Mono',baseline),('Palm',corrected)]:
  first=record[method]['offset']+12
  batch=block[first:first+n].copy();batch['frame']-=first
  pose=E/(k+'-'+method+'-ue.bin')
  batch.tofile(pose)
  actual=joints(pose,names)[0]
  mask=output['valid']
  delta=10*np.linalg.norm(actual[mask]-data['xyz'][mask],axis=-1)
  info=dict(peakMm=float(delta.max()),sha=sha(pose),offset=first,count=n)
  assert info['peakMm']<.02
  print(k,method,info)
  summary[method]=info
 save(E/(k+'-comparison.json'),dict(tracks=summary,lock=sha(E/(k+'-comparison-lock.json')),ue=sha(root/'verified.json')))
if __name__=='__main__':
 for k in sys.argv[1:]:realplay(k)

