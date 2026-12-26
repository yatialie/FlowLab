"""Read-only link, signatures, frame count and scoring checks for Head01."""
import csv,ast
from html.parser import HTMLParser
from evaluate import *
from play import METHODS
def stamps(p,n):
 info=probe(p);assert (int(info['nb_frames']),info['avg_frame_rate'])==(n,'60/1')
 video=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','json',str(p)],creationflags=FLAGS))
 times=np.sort([float(z['pts_time'])for z in video['packets']])
 assert len(times)==n and abs(times-np.arange(n)/60).max()<1.e-6
for path in [*S.glob('*.py'),*(L/'Scripts').glob('*.py')]:ast.parse(path.read_text(encoding='utf8'))
for k in SCENES:
 gt=truth(k)
 p=load(I/(k+'.json'));assert len(gt)==p['frames']
 for cam in 'AB':
  stem=k+'-'+cam;folder=B/stem;ref=D/'Original'/(stem+'.mp4')
  cap=load(folder/'verified.json');cfg=cap['cfg']
  assert sha(DLL)==cfg['build'] and sha(I/(k+'.scene'))==cfg['scene'] and sha(T/(k+'.src'))==cfg['track']
  assert len(list(folder.glob('*.jpg')))==len(gt)
  assert sha(ref)==p[cam]==load(ref.with_suffix('.json'))['sha']
  assert load(ref.with_suffix('.json'))['input']==sha(folder/'verified.json')
  stamps(ref,len(gt))
  for w in (3840,1920):
   js=load(J/f'{stem}-{w}-pixels.json')
   assert js['cfg']['source']==p[cam] and len(js['pixels'])==len(gt)
   assert js['cfg']['shape']==sha(I/'geometry.json') and js['cfg']['detection']==sha(S/'detect_tags.py')
 print(k,len(gt),'timing, camera readbacks and inputs verified')
lock=load(E/'replay-lock.json')
play=load(E/'replayed.json')
assert play['lock']==sha(E/'replay-lock.json') and lock['track']==sha(T/'Replays.src') and play['record']==sha(B/'Replays/verified.json')
assert len(lock['segments'])==12
assert abs(readcam(B/'Replays/views.bin')[1]).max()<1.e-6
for segment in lock['segments']:
 k=segment['clip'];key=k+'-'+segment['method']+'-fit'
 assert segment['track']==sha(T/(key+'.src')) and sha(E/(k+'-fit.json'))==segment['lock']
 assert play['checks'][key]['sha']==sha(E/(key+'.bin'))
 assert play['checks'][key]['peakMm']<.01 and play['checks'][key]['peakDeg']<.01
 scores=load(E/(k+'-fit.json'))
 assert sha(S/'hands.py')==scores['script']
 for name,d in scores['derived'].items():assert d==sha(L/'Scripts'/name)
 r=scores['results'][segment['method']]
 assert r['solution']==sha(J/key/'solution.npz')
 if r['transforms']:assert r['transforms']==sha(E/f'{k}-3840-calibration.npz')
 for tag,value in r['observations'].items():assert value==sha(J/(k+'-'+tag)/'rays.npz')
for w in (3840,1920):
 states=[];error=[];fixed=[]
 for k in SCENES[1:]:
  d=get(k,w);gt=truth(k);s=d['status']
  states.extend(s);error.extend(err(d['hybrid'],gt));fixed.extend(err(d['static'],gt))
  assert np.all(np.isfinite(d['hybrid'][:,0,0])==(s>0))
  assert np.all(np.isfinite(d['direct'][:,0,0])==(s>1))
  if w==3840:
   x=np.load(E/(k+'-score.npz'));assert np.array_equal(x['status'],s)
   for m in METHODS:
    assert np.array_equal(x[m+'_tip']<20,x[m+'_hit'])
    assert x[m+'_hit'].sum()==load(E/'hands.json')[k][m]['hits']
   a,b=[np.load(J/(k+'-'+m+'-fit')/'solution.npz')for m in ['A','Dynamic']]
   for field in ['valid','xyz']:assert np.array_equal(a[field][s==0],b[field][s==0])
   assert np.array_equal(x['A_hit'][s==0],x['Dynamic_hit'][s==0])
   assert np.allclose(x['A_wrist'][s==0],x['Dynamic_wrist'][s==0],atol=.001,equal_nan=True)
 stats=load(E/'spatial.json')[str(w)]['all']
 mask=np.array(states)>0
 assert stats['states']==np.bincount(states,minlength=5).tolist() and len(states)==480
 assert stats['hybrid']==summary(np.asarray(error))
 print(w,stats['states'],'same-frame fixed vs hybrid',np.median(np.asarray(fixed)[mask,2]),np.median(np.asarray(error)[mask,2]))
for which in ['Spatial','Hands']:
 receipt=load(E/(which+'-verified.json'));p=C/(which+'.mp4')
 assert receipt['video']==sha(p)and max(receipt['maxMAE'])<5 and receipt['script']==sha(S/'film.py')
 assert receipt['result']==sha(E/('spatial.json' if which=='Spatial' else 'hands.json'))
 stamps(p,2400)
 c=E/(which+'-frames.csv');assert sha(c)==receipt['csv']
 with c.open(encoding='utf-8-sig')as f:rows=list(csv.DictReader(f))
 assert len(rows)==2400
 for i,r in enumerate(rows):
  j=i if i<480 else (i-480)//4
  clip,frame=('Rifle',j) if j<132 else ('Pistol',j-132) if j<252 else ('Turn',j-252)
  assert (int(r['output']),r['clip'],int(r['frame']))==(i,clip,frame)
  assert float(r['speed'])==(1 if i<480 else .25)
 print(which,'2400 timestamps and frame map verified')
for p in [D/'Report.md',S.parent/'Report.md',S.parent/'README.md',ROOT/'项目开发总计划书.md']:
 for uri in re.findall(r'\]\(([^)]+)\)',p.read_text('utf8')):
  if not uri.startswith(('http','#')):assert (p.parent/uri.split('#')[0]).exists(),(p,uri)
class Local(HTMLParser):
 def handle_starttag(self,tag,attrs):
  for k,x in attrs:
   if k in ('href','src','poster') and not x.startswith(('#','http')):assert (D/x).is_file(),x
Local().feed((D/'Review.html').read_text('utf8'))
assert load(E/'browser.json')['errors']==[]
print('Head01 PASS')

