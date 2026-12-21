"""Fresh independent aggregation, release checks and local source snapshot."""
from lab import *
from take import guard
import csv,zipfile,re
from urllib.parse import unquote
def pack():
 # Include the fixture code but no engine installation, credentials, weights or stock assets.
 z=D/'LensLab-Scripts.zip'
 group=list((L/'Scripts').glob('*'))+[L/'Stage/NightShift.uproject']+[p for p in (L/'Stage/Source').rglob('*')if p.suffix in ('.h','.cpp','.cs')]
 with zipfile.ZipFile(z,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as out:
  for p in group:
   if p.is_file():
    if p.suffix=='.py':compile(p.read_bytes(),str(p),'exec')
    out.write(p,'LensLab/'+p.relative_to(L).as_posix())
 with zipfile.ZipFile(z)as check:
  assert not check.testzip()
 return sha(z)
def review():
 g=guard()
 cp(Q/'plan.json',E/'plan.json');cp(Q/'inputs-ready.json',E/'native-receipt.json')
 info=load(E/'Rebound.json');previous=load(E/'Results.json')
 clip={};nframes=0
 for k in MOVES:
  for f in FOVS:
   key=k+str(f);dst=D/'Cases'/key
   assert load(dst/'recording.json')['plan']==g
   stats=info['shots'][key]
   z=np.load(E/(key+'-same.npz'));orig=z['ref'];p=z['pred'];v=z['valid'];t=z['obs']
   target=orig[:,:,4::4]-orig[:,:,:1];inferred=p[:,:,4::4]-p[:,:,:1]
   raw=mag(target-inferred)*10
   assert np.array_equal(raw<20,z['pck'])
   assert int((raw<20).sum())==stats['allTips']['hits']
   assert np.all(np.isnan(p[~v]))and np.all(np.isfinite(p[v]))
   assert np.array_equal(v,np.load(dst/'Hands.npz')['valid'])
   directly=np.load(E/(key+'-metrics.npz'))
   assert np.array_equal(t,directly['obs'])and np.array_equal(v,directly['valid'])
   wrist=10*mag(p[:,:,0]-orig[:,:,0])
   assert np.nanmax(np.abs(wrist-directly['wrist']))<.01
   assert abs(np.nanmedian(wrist)-stats['wristMm']['median'])<.002
   assert sha(dst/'template.bin')==load(dst/'native.json')['poses']
   assert sha(dst/'rebound.bin')==load(dst/'rebound.json')['file']
   if f!=90:
    assert sha(dst/'rebound.bin')==sha(B/('Game'+key)/'poses.bin')
   assert sha(D/'Original'/(key+'.mp4'))==load(dst/'receipt.json')['input']
   nframes+=len(v)
   assert load(dst/'native.json')['actual']['peakMm']<.01
   assert load(dst/'rebound.json')['peakMm']<.01
   assert (Q/(key+'-same.src')).exists()
   if f==110:assert sha(dst/'template.bin')==sha(D/'Cases'/('Bare'+key)/'template.bin')
   clip[key]=dict(n=len(v),active=int(v.sum()),hits=int((raw<20).sum()),actor=sha(dst/'rebound.bin'),original=sha(dst/'template.bin'))
 assert nframes==756
 data=json.loads((D/'Review.html').read_text(encoding='utf8').split('id="dataset" type="application/json">',1)[1].split('</script>',1)[0])
 assert len(data)==8
 frameCount=0
 for key in data:
  dst=D/'Cases'/key
  tt=load(dst/'verified.json')
  frameCount+=tt['frames'];assert tt['frames']==len(data[key]['frames'])
  assert tt['movie']==sha(C/(key+'-Compare.mp4'))and tt['peakMm']<.01 and sha(dst/'UE-pose.bin')==tt['readback']
  assert load(dst/'recording.json')['input']==sha(D/'Original'/(key+'.mp4'))
  assert load(dst/'receipt.json')['result']==sha(dst/(key+'.ahp'))
  assert load(E/(key+'-same-decode.json'))['video']==sha(C/(key+'-Same.mp4'))
  assert all((dst/f).exists()for f in ['UE-Game90.cmd','UE-Source.cmd','UE-Reconstruction.cmd',key+'.blend',key+'.fbx'])
  assert load(C/(key+'-sync.json'))['fullDecode']and not load(C/(key+'-sync.json'))['blackFrames']
  cp(R/'Check'/(key+'-blender.json'),E/(key+'-blender.json'))
  metrics=load(E/(key+'-blender.json'))
  assert metrics['bones']==66 and metrics['sourceFps']==60 and len(metrics['samples'])==31 and metrics['maxMm']<.01
  if key.startswith('Bare'):continue
  assert sum(sum(sum(x is not None and x<20 for x in h['e'])for h in row)for row in data[key]['frames'])==clip[key]['hits']
 assert frameCount==1008
 with (E/'rebound-per-hand.csv').open(encoding='utf-8-sig') as fd:
  rows=list(csv.DictReader(fd));assert len(rows)==1512
 for f in FOVS:
  v=info['views'][str(f)];records=[r for r in rows if int(r['hfov'])==f]
  assert len(records)==504
  assert sum(int(r['relief_hits20'])for r in records)==v['allTips']['hits']
  assert sum(int(r['eligible'])for r in records)==v['inside']
  assert sum(int(r['eligible'])*(1-int(r['active']))for r in records)==v['miss']
  assert sum(int(r['eligible'])*(1-int(r['direct']))for r in records)==v['observedMiss']
  assert v['sharedHands']==429
 for k in ('Rifle','Pistol','GameView','ItemTest'):
  name=k+'-Game90' if k in MOVES else k
  record=load(E/(k+'-game-decode.json'if k!='ItemTest'else'ItemTest-decode.json'))
  assert sha(C/(name+'.mp4'))==record['video']
  assert record['n']==int(probe(C/(name+'.mp4'))['nb_frames'])
 for name in ('launch-source','launch-playback'):assert any('through 2.2000'in x for x in load(E/(name+'.json'))['proof'])
 log=load(E/'review-check.json');assert len(log['movies'])==8 and not log['errors']and len(log['sizes'])==7
 msg=(D/'Report.md').read_text(encoding='utf8');columns=0
 for row in msg.splitlines():
  if not row.startswith('|'):columns=0;continue
  if columns:assert row.count('|')==columns,row
  columns=row.count('|')
 archive=pack()
 refs=re.findall(r'\]\(([^)]+)\)',msg)
 for link in refs:
  if link!='Checks/Release.json':assert (D/unquote(link.partition('#')[0])).is_file(),link
 output=dict(utc=now(),mainFrames=nframes,controlFrames=frameCount-nframes,totalFrames=frameCount,mainHandRows=len(rows),episodes=clip,links=len(refs),checks='Runtime transforms, video decode, same-frame overlays, masks, counts, UI, contact QA and native Blender / FBX round trip. No proof of generalization to physical cameras.',scriptSnapshot=archive,locked=sha(Q/'plan.json'))
 store(E/'Release.json',output)
 names=sorted(p for p in D.rglob('*')if p.is_file()and p.name!='SHA256SUMS.txt')
 assert not any('partial' in p.name or '.part.'in p.name for p in names)
 file=D/'SHA256SUMS.txt';file.write_text(''.join(sha(p)+'  '+p.relative_to(D).as_posix()+'\n'for p in names),encoding='utf8')
 for line in file.read_text(encoding='utf8').splitlines():
  h,f=line.split('  ',1);assert sha(D/f)==h,f
 print('FINAL PASS',frameCount,len(names),sum(p.stat().st_size for p in names),len(refs),flush=True)
if __name__=='__main__':review()
