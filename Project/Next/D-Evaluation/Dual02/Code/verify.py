"""Read-only verification of R01 inputs, readbacks, scores, HTML, local links and movie frame maps."""
from geometry import *
from pathlib import Path
import csv,ast
from html.parser import HTMLParser
base=D.parent
cd=Path(__file__).resolve().parent
def read(name):return load(base/'Checks'/(name+'.json'))
batch=read('batch');stats=read('comparison')
assert sha(T.parent/'All.src')==batch['sha']
proof=load(L/'Render/B0/Full/verified.json')
assert proof['readback']==sha(L/'Render/B0/Full/poses.bin')
assert proof['cfg']['track']==batch['sha']
for p in list(cd.glob('*.py'))+list(S.glob('*.py')):ast.parse(p.read_text('utf-8'))
for j in range(8):
 folder=L/'Render'/('Plate'+str(j))
 x=load(folder/'proof.json')
 assert x['cfg']['build']==sha(DLL) and x['cfg']['board']==sha(L/'Inputs/board.txt')
 assert len(x['images'])==16 and all(sha(folder/('%06d.jpg'%i))==digest for i,digest in enumerate(x['images']))
for v in ('B0','B1','B2'):
 path=base/v;checks=path/'Checks';lock=load(checks/'lock.json')
 assert lock['UE']==sha(DLL)
 for name,digest in lock['algorithm'].items():assert sha(S/name)==digest
 for k in M:
  head=load(checks/(k+'-capture.json'));assert head['sameSkeletonBytes'] and head['allBones']==89
  for cam in 'AB':
   assert head['input'][cam]==sha(path/'Original'/(k+'-'+cam+'.mp4'))
  for mode in ('Single','OnlyB','Dual'):
   key=k+'-'+mode;track=lock['tracks'][k][mode]
   case=path/'Cases'/key
   assert sha(case/(key+'.src'))==track['src']==sha(T.parent/v/(key+'.src'))
   assert sha(J.parent/v/key/'solution.npz')==track['estimation']['solution']
   assert track['estimation']['input']==[sha(J.parent/v/(k+'-'+cam)/'rays.npz') for cam in {'Single':'A','OnlyB':'B','Dual':'AB'}[mode]]
   ue=load(checks/(key+'-ue.json'))
   assert ue['ue']['readback']==sha(case/'poses.bin') and ue['checkpoint']==sha(checks/'lock.json')
   assert ue['peakMm']<.01 and ue['peakDeg']<.01
   arr=np.load(checks/(key+'.npz'))
   assert np.array_equal(arr['hit'],arr['tip']<20)
   assert np.array_equal(arr['obs'],arr['A']|arr['B'])
   if mode=='OnlyB':assert not arr['A'].any()
   if mode=='Single':assert not arr['B'].any()
 assert stats[v]['All']['dual']['all']['b']==read('stress')[v]['nominal']['hits']
 clip=path/'Clips/Compare.mp4'
 m=load(checks/'Compare-verified.json')
 assert m['sha']==sha(clip) and m['lock']==sha(checks/'lock.json') and m['scores']==sha(checks/'scores.json')
 assert m['script']==sha(cd/'movie.py') and m['batch']==sha(base/'Checks/batch.json')
 assert max(m['maxThumbMAE'])<3.5
 times=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','json',str(clip)],creationflags=FLAGS))
 stamps=np.sort([float(z['pts_time']) for z in times['packets']])
 assert len(stamps)==1260 and abs(stamps-np.arange(1260)/60).max()<=1.e-6
 csvfile=checks/'Compare-frames.csv';assert sha(csvfile)==m['map']
 with csvfile.open(encoding='utf-8-sig',newline='')as file:rows=list(csv.DictReader(file))
 assert len(rows)==1260
 for i,r in enumerate(rows):
  j=i if i<252 else (i-252)//4
  assert (int(r['frame']),r['source'],int(r['original']))==(i,'Rifle' if j<132 else 'Pistol',j if j<132 else j-132)
 print(v,'1260 frames, 4 panels, time, RGB, UE and score locks passed')
with (base/'Checks/paired.csv').open(encoding='utf-8-sig')as file:assert len(list(csv.DictReader(file)))==7560
for path in [base/'Report.md',cd.parent/'R01.md',cd.parent/'README.md',cd.parent/'Run.md',cd.parent.parent/'Dual03/README.md',ROOT/'项目开发总计划书.md']:
 for target in re.findall(r'\]\(([^)]+)\)',path.read_text('utf8')):
  if not target.startswith(('http','#')):assert (path.parent/target.split('#')[0]).exists(),(path,target)
class LinkCheck(HTMLParser):
 def handle_starttag(self,tag,attrs):
  for key,link in attrs:
   if key in ('href','src','poster') and not link.startswith(('#','http')):assert (base/link).exists(),link
LinkCheck().feed((base/'Review.html').read_text(encoding='utf8'))
assert read('browser')['errors']==[]
print('128 calibration frames, 18 UE replays, 7560 finger comparisons, 3780 output frames and report links verified')
