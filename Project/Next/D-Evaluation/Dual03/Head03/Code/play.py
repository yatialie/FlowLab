"""Lock the sensor comparisons and play at the moving-camera origin represented in A-local coordinates."""
from dual import *
METHODS=('A','D','B','Wall','Motion','Full')
CLIPS=SCENES
def create(clip):
 chunks=[];segments=[];offset=0
 header=None
 for k in [clip]:
  lock=load(E/(k+'-fit.json'))
  assert lock['script']==sha(S/'solve.py')
  for f,d in lock['derived'].items():assert sha(L/'Scripts'/f)==d
  for method in (METHODS if clip in SCENES else ('A','D')):
   key=k+'-'+method+'-fit'
   p=T/(key+'.src')
   record=lock['results'][method]
   assert sha(p)==record['track'] and sha(J/key/'solution.npz')==record['solution']
   if method in ('A','D'):assert set(record['observations'])=={'A'}
   if method=='B':assert set(record['observations'])=={'B'}
   if record['inputs'].get('cal'):assert sha(E/(k+'-base-poses.npz'))==record['inputs']['cal']
   n,names=stream_header(p);raw=p.read_bytes()
   start=20+32*len(names);step=28*(len(names)+1)
   header=header or raw[:start]
   assert raw[:4]==header[:4]and raw[8:start]==header[8:]and len(raw)==start+n*step
   chunks.append(raw[start:start+step]*12+raw[start:]+raw[-step:]*2)
   segments.append(dict(clip=k,method=method,count=n,offset=offset+12,track=sha(p),lock=sha(E/(k+'-fit.json'))))
   offset+=n+14
 track=T/(clip+'-Replays.src')
 track.write_bytes(header[:4]+struct.pack('<i',offset)+header[8:]+b''.join(chunks))
 plan=dict(total=offset,segments=segments,track=sha(track),build=sha(DLL),script=sha(Path(__file__)))
 if (E/(clip+'-replay-lock.json')).exists():assert load(E/(clip+'-replay-lock.json'))==plan
 else:save(E/(clip+'-replay-lock.json'),plan)
 return track,plan
def play(clip):
 track,plan=create(clip)
 folder=capture(clip+'-Replays',track,None,0,1920,False,load(I/(clip+'.json'))['estimatedHFOV']['A'])
 n,names=stream_header(track)
 frames=np.fromfile(folder/'poses.bin',dtype=[('frame','<i4'),('poses','<f4',(len(names),7))])
 assert len(frames)==n and np.array_equal(frames['frame'],np.arange(n))
 cam,origin=readcam(folder/'views.bin')
 assert abs(origin).max()<1.e-6 and abs(cam-np.eye(3)).max()<1.e-6
 ids=[names.index(name+'_'+s)for s in ('l','r')for name in ['hand']+[d+'_0'+str(i) for d in ('thumb','index','middle','ring','pinky') for i in (1,2,3)]]
 results={}
 for d in plan['segments']:
  k,method=d['clip'],d['method'];key=k+'-'+method+'-fit';begin=d['offset'];count=d['count']
  block=frames[begin:begin+count].copy()
  block['frame']-=begin
  p=E/(key+'.bin');block.tofile(p)
  measured=readback(p,names)
  expected=np.load(Q/(key+'-mapped.npz'))
  pts=measured[:,ids,:3];r=Rot.from_quat(measured[:,ids,3:].reshape(-1,4)).as_matrix().reshape(count,32,3,3)
  peak=float(10*np.linalg.norm(pts-expected['p'][:,ids],axis=-1).max())
  angle=float(np.degrees(Rot.from_matrix((r.swapaxes(-1,-2)@expected['r'][:,ids]).reshape(-1,3,3)).magnitude()).max())
  print('UE',k,method,peak,angle,utc(),flush=True)
  assert peak<.01 and angle<.01
  results[key]=dict(peakMm=peak,peakDeg=angle,sha=sha(p))
 save(E/(clip+'-replayed.json'),dict(record=sha(folder/'verified.json'),lock=sha(E/(clip+'-replay-lock.json')),checks=results))
if __name__=='__main__':
 for clip in sys.argv[1:] or CLIPS:play(clip)

