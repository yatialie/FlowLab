"""One continuous -game run to limit cold starts. Warm up identical first pose before every sequence.
Frame IDs in exported readbacks are local. Concatenated original UE recording and offsets retained.
"""
from pathlib import Path
import os,sys
os.environ['VIEW']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[5]/'Hands/LensLab_Dual02/Scripts'))
from dual import *
modes=('Single','OnlyB','Dual')
def index():
 rows=[]
 for v in ['B0','B1','B2']:
  lock=D.parent/v/'Checks/lock.json';plan=load(lock)
  assert sha(DLL)==plan['UE']
  for mode in modes:
   for k in M:
    key=k+'-'+mode
    track=T.parent/v/(key+'.src')
    assert sha(track)==plan['tracks'][k][mode]['src']
    rows.append((v,k,mode,track,sha(lock)))
 return rows
def batch(rows):
 chunks=[];offsets=[];total=0
 header=None
 for v,k,mode,p,lock in rows:
  n,names=stream_header(p)
  info=p.read_bytes()
  stop=20+32*len(names);step=28*(len(names)+1)
  header=header or info[:stop]
  assert info[:4]==header[:4]and info[8:stop]==header[8:]and len(info)==stop+n*step
  chunks.append(info[stop:stop+step]*12+info[stop:]+info[-step:]*2)
  offsets.append(dict(v=v,k=k,mode=mode,start=total+12,count=n,track=sha(p),lock=lock))
  total+=12+n+2
 track=T.parent/'All.src'
 track.write_bytes(header[:4]+struct.pack('<i',total)+header[8:]+b''.join(chunks))
 save(D.parent/'Checks/batch.json',dict(total=total,map=offsets,sha=sha(track),version=sha(Path(__file__))))
 folder=capture('Full',track,0,1920,False)
 video=load(folder/'verified.json')
 frames=np.fromfile(folder/'poses.bin',dtype=[('frame','<i4'),('poses','<f4',(len(names),7))])
 assert len(frames)==total and np.array_equal(frames['frame'],np.arange(total))
 seq=readback(folder/'poses.bin',names)
 for meta,(v,k,mode,p,lock)in zip(offsets,rows):
  begin=meta['start'];n=meta['count']
  key=k+'-'+mode;case=D.parent/v/'Cases'/key;case.mkdir(exist_ok=True)
  block=frames[begin:begin+n].copy()
  block['frame']-=begin;block.tofile(case/'poses.bin')
  shutil.copy2(p,case)
  measured=readback(case/'poses.bin',names)
  assert np.array_equal(measured,seq[begin:begin+n])
  expected=np.load(Q.parent/v/(key+'-mapped.npz'))
  ids=[names.index(name+'_'+s)for s in ('l','r')for name in ['hand']+[d+'_0'+str(i) for d in ('thumb','index','middle','ring','pinky') for i in (1,2,3)]]
  pts=measured[:,ids,:3];r=Rot.from_quat(measured[:,ids,3:].reshape(-1,4)).as_matrix().reshape(n,32,3,3)
  peak=float(10*np.linalg.norm(pts-expected['p'][:,ids],axis=-1).max())
  angle=float(np.degrees(Rot.from_matrix((r.swapaxes(-1,-2)@expected['r'][:,ids]).reshape(-1,3,3)).magnitude()).max())
  assert peak<.01 and angle<.01
  proof=dict(cfg=dict(video['cfg'],track=sha(p),frames=n),batch=video['readback'],offset=begin,readback=sha(case/'poses.bin'))
  save(case/'verified.json',proof)
  save(D.parent/v/'Checks'/(key+'-ue.json'),dict(checkpoint=lock,peakMm=peak,peakDeg=angle,ue=proof))
  print('UE',v,key,begin,n,peak,angle,flush=True)
if __name__=='__main__':
 batch(index())
 for v in range(3):
  os.environ['VIEW']=str(v)
  run([sys.executable,'-B','-u',S/'score.py'])

