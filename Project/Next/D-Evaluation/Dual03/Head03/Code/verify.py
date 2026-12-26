"""Read-only Head03 verification. With two arguments also verify both phone archives."""
from dual import *
import csv,zipfile,ast
from html.parser import HTMLParser
for path in [*S.glob('*.py'),*(L/'Scripts').glob('*.py')]:ast.parse(path.read_text('utf8'))
for k in SCENES:
 a=B/(k+'-A');b=B/(k+'-B');z=load(Q/(k+'-raw-z.json'))
 assert len(z)==len(readcam(a/'views.bin')[0])
 assert all(sha(a/('%06d.z16'%i))==v for i,v in enumerate(z))
 assert sha(a/'poses.bin')==sha(b/'poses.bin')
 for c in 'AB':
  p=B/(k+'-'+c);q=load(p/'verified.json')
  assert q['cfg']['build']==sha(DLL) and sha(p/'views.bin')==q['views']
  assert sha(D/'Original'/(p.name+'.mp4'))==load(I/(k+'.json'))[c]
 rec=load(E/(k+'-sensor.json'));assert rec['code']==sha(S/'simulate.py')
 assert all(sha(L/'Recordings'/k/p)==v for p,v in rec['files'].items())
 replay=load(E/(k+'-replayed.json'))
 assert replay['lock']==sha(E/(k+'-replay-lock.json')) and replay['record']==sha(B/(k+'-Replays')/'verified.json')
 assert len(replay['checks'])==6
 for name,info in replay['checks'].items():
  assert info['sha']==sha(E/(name+'.bin')) and info['peakMm']<.01
 metrics=np.load(E/(k+'-score.npz'))
 for method in ('A','D','B','Wall','Motion','Full'):
  hits=metrics[method+'_hit'];assert np.array_equal(hits,metrics[method+'_tip']<20)
  assert int(hits.sum())==load(E/'hands.json')[k][method]['hits']
 print(k,len(z),'UE scene depth, camera/hand readbacks x6 and scores OK')
for i,k in enumerate(['Phone','Cup']):
 folder=L/'Recordings'/k;data=D/'Cases'/k
 src=load(folder/'source.json')
 n=src['frames']
 if len(sys.argv)>i+1:assert sha(sys.argv[i+1])==src['zip']
 assert sha(folder/'rgb.mp4')==src['originalRGB'] and sha(folder/src['inputFile'])==src['rgb']
 od=np.load(folder/'timing.npz');z=np.load(folder/'depth.npz')
 assert z['z'].shape==z['conf'].shape==(n,192,256)
 out=np.load(data/'tracked.npz');r=load(data/'tracked.json')
 assert r['source']==sha(data/'tracked.npz') and r['csv']==sha(data/'tracked.csv')
 assert np.array_equal(od['time'],out['time']) and np.all(np.diff(out['time'])>0)
 v=out['valid'];p=out['camera_m'];world=out['world_m']
 assert v.sum()==r['direct']+r['temporal']+r['rgb']==n-r['missing']
 pred=np.einsum('nij,nhpj->nhpi',od['R'],p)+od['center'][:,None,None]/100
 assert np.allclose(world,pred,equal_nan=True) and np.isnan(p[~v]).all()
 a=np.load(J/(k+'-A-fit/solution.npz'))['xyz'].astype(float)
 assert np.max(np.abs((p-p[:,:,:1])[v]*100-(a-a[:,:,:1])[v]))<1.e-5
 assert load(E/(k+'-stable-ue.json'))['peak']<.02
 assert load(E/(k+'-stable-ue.json'))['poses']==sha(B/(k+'-Stable')/'poses.bin')
 with (data/'tracked.csv').open(encoding='utf-8-sig')as f:
  rows=list(csv.DictReader(f));assert len(rows)==n*21
  assert sum(row['source']=='missing'for row in rows)==r['missing']*21
 print(k,n,'timestamps, masked exports, units, finger directions and UE readback OK')
with zipfile.ZipFile(D/'HandTracks.zip')as archive:
 assert archive.testzip() is None
 for k in ('Phone','Cup'):
  for f in ('tracked.csv','tracked.npz','tracked.json'):assert archive.read(k+'/'+f)==(D/'Cases'/k/f).read_bytes()
for label in ('Phone','Cup','UE','Pose'):
 receipt=load(E/(label+'-verified.json'));p=C/(label+'.mp4')
 assert receipt['file']==sha(p)and max(receipt['maxMAE'])<6 and sha(S/('posefilm.py'if label=='Pose'else 'films.py'))==receipt['script']
 hz=30 if label=='Cup'else 60
 pts=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','json',str(p)],creationflags=FLAGS))
 times=np.sort([float(z['pts_time'])for z in pts['packets']]);assert max(abs(times-np.arange(len(times))/hz))<1.e-6
 path=E/(label+'-frames.csv');assert sha(path)==receipt['map']
 with path.open(encoding='utf-8-sig')as f:rows=list(csv.DictReader(f))
 assert len(rows)==len(times)==receipt['frames']
 if label in ('Phone','Cup'):
  ts=np.load(L/'Recordings'/label/'timing.npz')['time'];seen=[row for row in rows if row['repeat']=='0']
  assert np.array_equal([int(row['source'])for row in seen],np.arange(len(ts)))
  assert np.max(abs(np.array([int(r['output'])for r in seen])/hz-ts))<=.5/hz+.00001
 else:
  for i,row in enumerate(rows):
   j=i if i<360 else (i-360)//4
   assert (row['clip'],int(row['source']))==(('Rifle',j) if j<132 else ('Pistol',j-132)if j<252 else ('Free',j-252))
 print(label,len(times),'complete video and timestamps OK')
class Check(HTMLParser):
 def handle_starttag(self,tag,attrs):
  for key,target in attrs:
   if key in ('href','src','poster')and not target.startswith(('#','http')):assert (D/target).exists(),target
Check().feed((D/'Review.html').read_text('utf8'))
for file in (D/'Report.md',S.parent/'README.md',ROOT/'项目开发总计划书.md'):
 if not file.exists():continue
 for href in re.findall(r'\]\(([^)]+)\)',file.read_text('utf8')):
  if not href.startswith(('http','#')):assert (file.parent/href.split('#')[0]).exists(),href
print('Head03 PASS')

