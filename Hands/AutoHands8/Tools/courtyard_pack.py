"""Local source addendum. No footage, external dependencies, credentials or third-party weights in the snapshot."""
from courtyard_delivery import *
import zipfile,hashlib
def sources():
 files=read(E/'model.json')['files']
 select=[k for k in files if k.startswith('Tools/')and k.endswith('.py')]
 for name in ('egofield82 association8 damping8 velocity8 solve82 palm82 near_game82 pipeline record stream quality final8 identity8 sustain8 veil8 outside8 ellipse8 shadow  motion_review8 surface_report8 skin_measure viewer badges live8 viewport runtime_pose8 reopen roundtrip freeze8 validate8 reel8 compare_presence8 holdout82 surveyextra8 courtyard_run courtyard_eval courtyard_version courtyard_delivery courtyard_player courtyard_spots courtyard_replay courtyard_takecheck courtyard_clips courtyard_summary courtyard_pack').split():
  select.append('Tools/'+name+'.py')
 select+=['Tools/review.html','RunNear.cmd','OpenFBX.cmd','NightShift/Source/NightShift/WatchMode.cpp','NightShift/Source/NightShift/WatchMode.h','Check/UI/verifyOutlast.cjs']
 select=sorted(set(select))
 name=D/'AutoHands82-Scripts.zip'
 with zipfile.ZipFile(name,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
  for rel in select:
   path=R/rel
   if rel in files:assert sha(path)==files[rel],rel
   if path.suffix=='.py':compile(path.read_bytes(),rel,'exec')
   z.write(path,'AutoHands8/'+rel)
 with zipfile.ZipFile(name)as z:
  assert not z.testzip()
  assert all(hashlib.sha256(z.read('AutoHands8/'+rel)).hexdigest()==sha(R/rel)for rel in select)
 store(E/'script-index.json',dict(sha256=sha(name),files=select,externalRuntime=True))
 print('SNAPSHOT',len(select),flush=True)
def validate_cli(log):
 text=Path(log).read_text(encoding='utf8',errors='replace')
 leaf=Path(text.split('OUTPUT_DIR ')[-1].splitlines()[0].strip());assert leaf.is_dir()
 data=read(leaf/'summary.json');rr=read(leaf/'runtime.json');sync=read(leaf/'Performance-sync.json')
 assert data['frames']==150 and data['profile']=='game'and rr['pose']['allFrames']and sync['fullDecode']and not sync['blackFrames']
 assert rr['capture']['app']==sha(PLAYER)
 check=read(E/'cli-regression.json')
 assert check['allFieldsEqual'] and check['solvedInput']==check['replayed']==sha(work()/'fusion.npz')
 store(E/'cli-smoke.json',dict(utc=stamp(),test='RunNear.cmd on five seconds of the source, native 30 fps; independently solved and played, not substituted in any delivered frame.',input=read(leaf.parent/'input.json'),folder=str(leaf),runtime=rr,sync=sync))
 print('CLI',leaf,flush=True)
def screen():
 where=Path((Q/'OutlastUE-path.txt').read_text())
 data=dict(np.load(T/'Hands.npz'));valid=data['valid'];present=valid.any(1)
 y=np.load(where/'Courtyard/frames.npz')['thumbs'].astype('i2')
 assert len(y)==6300 and (~present).any()
 backdrop=np.median(y[~present][::30],0)
 changed=np.sum(abs(y-backdrop)>10,axis=(1,2))
 project=np.load(T/'RigTargets.npz')['pixels'];joints=((project>=0)&(project<data['size'])).all(3).sum(2)
 offsets={str(k):int(np.sum((changed[3:-3]>8)!=present[3+k:len(present)-3+k])) for k in range(-3,4)}
 assert not offsets['0'] and int(((changed>8)!=present).sum())==0
 record=dict(sampleSize=[112,64],visibleFrames=int(present.sum()),noArmFrames=int((~present).sum()),allFrames=int(len(present)),visibleHandSamples=int(valid.sum()),withinFrame=int((joints[valid]>=3).sum()),pixelChangeRangeWhenActive=[int(changed[present].min()),int(changed[present].max())],maxPixelChangeWhenHidden=int(changed[~present].max()),nonmatchingSamplesPerOffset=offsets,note='UE-only foreground presence check in the fixed camera, no grading of source motion. Absolute luminance change >10 at >8 sampled pixels relative to the median idle plate.')
 store(E/'display.json',record)
 print('READBACK DISPLAY',record,flush=True)
def integrity():
 path=D/'SHA256SUMS.txt'
 items=sorted(f for f in D.rglob('*')if f.is_file()and f!=path and 'Saved'not in f.relative_to(D).parts)
 assert not any('.tmp.'in f.name or '.partial.'in f.name for f in items)
 hashes=[(sha(f),f.relative_to(D).as_posix())for f in items]
 path.write_text(''.join(f'{h}  {k}\n'for h,k in hashes),encoding='utf8')
 for line in path.read_text(encoding='utf8').splitlines():
  h,r=line.split('  ',1)
  assert sha(D/r)==h
 print('VERIFIED',len(items),sum(f.stat().st_size for f in items),flush=True)
if __name__=='__main__':
 for op in sys.argv[1:]:
  if op=='snapshot':sources()
  elif op=='screen':screen()
  elif op=='hash':integrity()
  else:validate_cli(op)
