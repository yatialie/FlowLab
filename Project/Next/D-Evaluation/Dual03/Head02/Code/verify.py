"""Read-only Head02 audit. Every clip, input and replay checked against the stored measurement."""
from judge import *
from html.parser import HTMLParser
import ast
for p in [*S.glob('*.py'),*(L/'Scripts').glob('*.py')]:ast.parse(p.read_text('utf8'))
def video(f,n):
 d=probe(f);assert d['avg_frame_rate']=='60/1' and int(d['nb_frames'])==n
 xs=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','json',str(f)],creationflags=FLAGS))
 t=np.sort([float(z['pts_time'])for z in xs['packets']]);assert len(t)==n and max(abs(t-np.arange(n)/60))<1.e-6
db=load(E/'spatial.json')
for k,(a,b,orig) in tests.items():
 q=load(J/k/'tracks.json');assert q['sha']==sha(J/k/'tracks.npz')
 assert q['cfg']['script']==sha(S/'tracks.py') and q['cfg']['features']==sha(S/'features.py')
 assert q['sha']==load(J/k/'blind.json')['input']
 for cam,folder in zip('AB',sources(k)):
  src=(Q if k=='Dim'else D/'Original')/(folder.name+'.mp4')
  receipt=load(folder/'verified.json');v=load(src.with_suffix('.json'))
  assert receipt['cfg']['track']==sha(T/(orig+'.src')) and receipt['cfg']['scene']==sha(I/(('Room' if k=='Dim' else a)+'.scene'))
  if k!='Dim':assert receipt['cfg']['build']==sha(DLL)
  assert v['input']==sha(folder/'verified.json') and v['sha']==q['cfg'][cam]==sha(src)
  video(src,db[k]['frames'])
 assert inspect(k,True)[0]==db[k]
 print(k,'video and camera',db[k]['valid'],db[k]['frames'])
for scene in ['Room','Other','Fast','Bare']:
 lines=(I/(scene+'.scene')).read_text().splitlines()
 assert all(x.startswith(('pose 0 ','1 ','4 '))for x in lines)
 assert len([s for s in lines if s.startswith('4 ')])==4
hands=load(E/'hands.json')
for k in ['Room','Other','Fast']:
 z=load(J/k/'scale.json')
 assert z['metric']==sha(J/k/'metric.npz') and z['code']==sha(S/'align.py')
 assert z['source']==sha(J/k/'blind.npz')and z['obs']==[sha(J/(k+'-'+cam)/'rays.npz')for cam in 'AB']
 assert z['sync']['offset']==0
 lock=load(E/(k+'-replay-lock.json')); replay=load(E/(k+'-replayed.json'))
 folder=B/(k+'-Replays')
 assert len(lock['segments'])==5 and replay['lock']==sha(E/(k+'-replay-lock.json')) and replay['record']==sha(folder/'verified.json')
 record=load(folder/'verified.json')
 assert record['cfg']['build']==sha(DLL) and record['cfg']['track']==sha(T/(k+'-Replays.src'))==lock['track']
 assert record['poses']==sha(folder/'poses.bin') and record['views']==sha(folder/'views.bin')
 assert len(list(folder.glob('*.jpg')))==lock['total']
 fit=load(E/(k+'-fit.json'))
 assert fit['script']==sha(S/'hands.py')
 assert load(E/(k+'-distance-only.json'))['lock']==sha(E/(k+'-fit.json'))
 for name,h in fit['derived'].items():assert h==sha(L/'Scripts'/name)
 a=np.load(E/(k+'-score.npz'))
 for seg in lock['segments']:
  m=seg['method'];key=k+'-'+m+'-fit'
  assert seg['track']==sha(T/(key+'.src'))and seg['lock']==sha(E/(k+'-fit.json'))
  f=fit['results'][m];assert f['solution']==sha(J/key/'solution.npz')
  for tag,obs in f['observations'].items():assert obs==sha(J/(k+('Solo' if m=='Solo' else '')+'-'+tag)/'rays.npz')
  if f['transforms']:assert f['transforms']==z['metric']
  assert replay['checks'][key]['sha']==sha(E/(key+'.bin'))and replay['checks'][key]['peakMm']<.01
  assert np.array_equal(a[m+'_hit'],a[m+'_tip']<20)
  assert a[m+'_hit'].sum()==hands[k][m]['hits']
 no=a['status']==0
 single=np.load(J/(k+'-A-fit')/'solution.npz')
 dual=np.load(J/(k+'-Dynamic-fit')/'solution.npz')
 assert np.array_equal(single['xyz'][no],dual['xyz'][no])
 assert np.array_equal(a['A_hit'][no],a['Dynamic_hit'][no])
 print(k,'all 5 UE readbacks checked. Fallback frames',int(no.sum()))
if '--data' in sys.argv:sys.exit(0)
for tag in ('Hands','Spatial'):
 f=C/(tag+'.mp4');v=load(E/(tag+'-verified.json'));video(f,2400)
 assert v['video']==sha(f) and v['script']==sha(S/'film.py')
 assert v['result']==sha(E/('hands.json'if tag=='Hands'else 'spatial.json'))and max(v['maxMAE'])<5
 path=E/(tag+'-frames.csv');assert v['csv']==sha(path)
 with path.open(encoding='utf-8-sig')as file:rows=list(csv.DictReader(file))
 assert len(rows)==2400
 for i,row in enumerate(rows):
  j=i if i<480 else (i-480)//4
  c,frame=('Room',j)if j<132 else ('Other',j-132) if j<252 else ('Fast',j-252)
  assert (int(row['output']),row['clip'],int(row['frame']))==(i,c,frame)
  assert float(row['speed'])==(1 if i<480 else .25)
 print(tag,'verified all',len(rows),'frames')
for p in [D/'Report.md',S.parent/'Report.md',S.parent/'README.md',ROOT/'项目开发总计划书.md']:
 for uri in re.findall(r'\]\(([^)]+)\)',p.read_text('utf8')):
  if not uri.startswith(('http','#')):assert (p.parent/uri.split('#')[0]).exists(),(p,uri)
class Local(HTMLParser):
 def handle_starttag(self,tag,attrs):
  for k,v in attrs:
   if k in ('href','src','poster')and not v.startswith(('#','http')):assert (D/v).is_file(),v
Local().feed((D/'Review.html').read_text('utf8'))
assert load(E/'browser.json')['errors']==[]
print('Head02 PASS')

