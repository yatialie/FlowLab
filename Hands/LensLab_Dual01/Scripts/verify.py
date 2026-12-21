"""Independent delivery checks for the sealed solve and both full-length UE comparisons."""
from dual import *
import csv
def verify_video(clip,total=1260):
 path=C/(clip+'.mp4')
 stamps=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','packet=pts_time,duration_time','-select_streams','v:0','-of','json',str(path)],creationflags=FLAGS))['packets']
 times=np.sort([float(p['pts_time']) for p in stamps])
 assert len(times)==total and abs(times-np.arange(total)/60).max()<=1.e-6
 q=load(E/(clip+'-verified.json'))
 assert sha(path)==q['sha'] and q['scores']==sha(E/'scores.json') and sha(E/(clip+'-frames.csv'))==q['map']
 with (E/(clip+'-frames.csv')).open(encoding='utf-8-sig')as f:
  rows=list(csv.DictReader(f));assert len(rows)==total
 for i,r in enumerate(rows):
  j=i if i<252 else (i-252)//4
  assert (int(r['frame']),r['source'],int(r['original']))==(i,'Rifle' if j<132 else 'Pistol',j if j<132 else j-132)
  assert float(r['speed'])==(1 if i<252 else .25)
 return dict(frames=len(times),sha=sha(path),maxStampError=float(abs(times-np.arange(total)/60).max()),rowsVerified=len(rows))
def light():
 path=C/'Preview.mp4';base=C/'Compare.mp4'
 if not path.exists():
  run(['ffmpeg','-v','error','-nostdin','-y','-threads','4','-i',base,'-an','-filter_threads','4','-vf','scale=1920:1080:flags=lanczos','-c:v','h264_nvenc','-preset','p5','-cq','18','-b:v','0','-maxrate','24M','-bufsize','48M','-pix_fmt','yuv420p','-g','30','-movflags','+faststart',path])
 assert probe(path)['avg_frame_rate']=='60/1'
 v=cv2.VideoCapture(str(path));n=0
 while True:
  ok,im=v.read()
  if not ok:break
  assert im.shape[:2]==(1080,1920) and im.std()>5 if n%90==0 else im.shape[:2]==(1080,1920)
  n+=1
 assert n==1260;v.release()
 return dict(sha=sha(path),frames=n,meta=probe(path))
def review():
 final=load(E/'scores.json');lock=load(E/'lock.json')
 for name,h in lock['algorithm'].items():assert sha(S/name)==h
 assert sha(DLL)==lock['UE']
 stats={}
 for k in M:
  capture_info=load(E/(k+'-capture.json'))
  assert capture_info['sameSkeletonBytes']
  for cam in 'AB':assert sha(D/'Original'/(k+'-'+cam+'.mp4'))==capture_info['input'][cam]
  m=np.load(BASE/'Checks'/(k+'110-same.npz'))['mask']
  stats[k]={}
  for mode in ['Mono','Single','Dual']:
   p=k+'-'+mode
   assert sha(D/'Cases'/p/(p+'.src'))==lock['tracks'][k][mode]['src']
   record=load(E/(p+'-ue.json'));assert record['checkpoint']==sha(E/'lock.json') and record['ue']['readback']==sha(D/'Cases'/p/'poses.bin')
   data=dict(np.load(E/(p+'.npz')));v=data['valid'];ref=data['ref'];x=data['pred']
   wrist=10*np.linalg.norm(x[:,:,0]-ref[:,:,0],axis=-1)
   error=10*np.linalg.norm((x[:,:,4::4]-x[:,:,:1])-(ref[:,:,4::4]-ref[:,:,:1]),axis=-1)
   score=(error<20)&v[...,None]
   assert score.sum()==final[k][mode]['allTips']['hits'] and np.array_equal(score,data['hit'])
   assert abs(np.median(wrist[v])-final[k][mode]['wrist']['median'])<.0001
   stats[k][mode]=dict(hits=int(score.sum()),fullSuccessFrames=np.flatnonzero(score.all((1,2))).tolist(),rightIndexHits=int(score[:,1,1].sum()),zeroPointsCandidateL=np.flatnonzero(data['A'][:,0]&~m[:,0].any(1)).tolist(),worstWristMm=float(np.nanmax(wrist)),worstIndex=list(map(int,np.unravel_index(np.nanargmax(wrist),v.shape))))
 with (E/'frames.csv').open(encoding='utf-8-sig')as f:
  rows=list(csv.DictReader(f))
 assert len(rows)==1512
 for mode in ('Mono','Single','Dual'):
  a=[r for r in rows if r['mode']==mode];assert len(a)==504
  assert sum(int(r['hit20'])for r in a)==final['All'][mode]['allTips']['hits']
 return stats
if __name__=='__main__':
 out=dict(lock=sha(E/'lock.json'),movies={c:verify_video(c)for c in ('Compare','Grip')},data=review(),preview=light())
 out.update(utc=utc())
 save(E/'release.json',out);print('PASS: UE readback, frozen code, 1512 rows, full frame and timestamp checks, 1080p copy')
