"""End-to-end checks. Production inference does not read the score tables, labels, title, or frame choices."""
from reel8 import *
from badges import states
from runtime_pose8 import fk
from stream import validate as verify_poses
from freeze8 import verify as check_lock
from datetime import datetime,timezone
from urllib.parse import unquote
from fractions import Fraction
import numpy as np,json,sys,re,zipfile,os,ast,csv,hashlib
cases=['Campaign','Arcade','Lab']
def validate_tables(folder,entry,n):
 d=dict(np.load(folder/'Hands.npz'));valid=d['valid'];obs=d['obs']
 assert valid.shape==(n,2) and not (obs&~valid).any()
 assert not (d['optical']&obs).any() and not (d['occlusion']&obs).any()
 for k in ('xyz','uv','actor_xyz'):assert np.isfinite(d[k][valid]).all(),k
 s=get(folder/'summary.json')
 assert s['playback']['anyHand']==int(valid.any(1).sum())and s['playback']['both']==int(valid.all(1).sum())
 assert s['playback']['framesWithoutOutput']==int((~valid.any(1)).sum())
 assert s['observed']==obs.sum(0).tolist() and s['shortFill']==(valid&~obs).sum(0).tolist()
 want=np.stack([obs,valid&~obs,d['secondary'],valid&~(((d['uv'][:,:,0]>=0)&(d['uv'][:,:,0]<d['size'])).all(-1)),d['weak'],d['optical'],d['adaptive'],d['withheld'],d['abrupt'],d['supplemental'],d['occlusion'],d['border'],d['corrected']],-1).reshape(n*2,-1).astype(int)
 for file in ('tracking.csv','finger_evidence.csv','events.csv','review.csv','joint_changes.csv','track_spans.csv'):
  if not (folder/file).exists()and file in ('joint_changes.csv','track_spans.csv')and folder.name=='Occlusion':continue
  with (folder/file).open(encoding='utf-8-sig')as f:
   rd=csv.reader(f);headers=next(rd);length=len(headers);m=0
   for j,row in enumerate(rd):
    assert length==len(row) and 0<=int(row[0])<n,(file,j,len(row),length)
    if file in ('tracking.csv','finger_evidence.csv'):
     t,h=divmod(j,2);assert int(row[0])==t and row[2]=='LR'[h]
     if file=='tracking.csv':assert int(row[3])==obs[t,h] and int(row[4])==valid[t,h]
     else:
      assert list(map(int,row[3:16]))==want[j].tolist(),(file,j,row[3:16],want[j])
      expected=[str(round(float(x),4)) if np.isfinite(x) and obs[t,h]else '' for x in d['tip_support'][t,h]]
      assert row[16:]==expected
    m+=1
   if file in ('tracking.csv','finger_evidence.csv'):assert m==2*n
 if entry is not None:
  trace=np.asarray(entry['trace']);assert trace.shape==(n*2,6) and np.array_equal(trace[:,0].reshape(n,2),states(d))
  import base64
  packed=np.frombuffer(base64.b64decode(entry['joints']),'<i2').reshape(n,2,2,21,2)
  with np.load(folder/'RigTargets.npz')as a:target=a['pixels']
  for j,p in enumerate([d['uv'],target]):
   ref=np.where(np.isfinite(p),np.rint((p/d['size']).clip(-1.8,2.8)*10000),-32768).astype('<i2')
   assert np.array_equal(ref,packed[:,j]),'overlay data changed'
  assert entry['n']==n and len(entry['marks'])==s['review']
 return dict(visible=valid.sum(0).tolist(),measured=obs.sum(0).tolist(),inferred=(valid&~obs).sum(0).tolist(),handFrameRows=n*2,visibleEither=int(valid.any(1).sum()),trackedBoth=int(valid.all(1).sum()),withoutOutput=int((~valid.any(1)).sum()))
def verify_match(k,entry=None,live=False):
 src,root,work,dest=setup(k)
 s=get(dest/'summary.json');source=get(Q/(k+'-source.json'));n=s['frames'];fps=s['fps'];t=n/fps
 assert [n,fps]=={'Lab':[7200,60],'Arcade':[10800,60],'Campaign':[25200,60]}[k]
 assert get(root/'measured.json')['sha256']==get(dest/'measured.json')['sha256']==source['sha256']==sha(src)
 assert get(dest/'measured.json')['cameraOverride']is None and get(dest/'measured.json')['quality']=='full'
 assert s['profile']=='game' and get(dest/'presence.json')['solverInput']==sha(work/'fusion.npz')
 assert get(dest/'presence.json')['model']==sha(R/'Models/bind12239.npz')
 if k=='Campaign':
  survey=get(R/'Check/campaign-presurvey.json')
  assert survey['source']==sha(src) and survey['solver']==sha(R/'Check/locked8.json') and survey['audit']==sha(R/'Bench/game_audit.json')
  assert sha(R/'Bench/visible_samples.json')==get(R/'Check/location-plan.json')['labels']
 proof=get(Q/(k+'-proof.json'));sync=get(Q/(k+'-sync.json'));receipt=proof['capture'];pose=proof['pose'];view=get(Q/(k+'-viewport.json'))
 assert receipt['input']==sha(src) and sha(dest/'Hands.npz')==receipt['evidence']
 assert receipt['file']==sha(dest/(k+'.ahp')) and receipt['app']==sha(PLAYER)
 assert n==sync['total']==pose['frames']==proof['jpegs'] and sync['fullDecode'] and sync['blackFrames']==0
 assert max(sync['maxMeanAbsoluteLumaDelta'])<6
 assert pose['allFrames'] and pose['bones']==66 and pose['peakMm']<.01 and pose['peakDeg']<.01
 assert (dest/'UE-pose.bin').stat().st_size==n*(4+28*66)
 assert verify_poses(dict(np.load(work/'delivery.npz')),dest/'UE-pose.bin')==pose
 finger=__import__('runtime_pose8');finger.validate(k)
 joints=get(R/'Check'/(k+'-runtime-fingers.json'))
 assert joints['peakJointDifferenceMm']<.01
 if view['fast']>=4:assert np.argmax(view['meanIoU_at_offset_minus2_through_plus2'])==2
 for file,ref,w,h in [('Compare','video',3840,1200),('UE','ue',2560,1440)]:
  clip=C/(k+'-'+file+'.mp4')
  meta=probe(clip)
  assert meta==sync[ref] and meta['width']==w and meta['height']==h and int(meta['nb_frames'])==n
  assert float(meta['duration'])==t and float(Fraction(meta['avg_frame_rate']))==fps and meta['codec_name']=='h264'
 assert get(dest/'delivery-between.json')['samples']==s['between'] and len(s['between'])>=4
 assert get(R/'Check'/(k+'-rig.json'))['asset']==sha(work/'delivery.npz')
 blender=get(R/'Check'/(k+'-blender.json'))
 assert len(blender['samples'])==31 and blender['bones']==66 and blender['maxMm']<.015 and blender['maxDeg']<.11
 for ext in ('.blend','.fbx'):assert (dest/(k+ext)).stat().st_size>10**6
 if entry is not None:
  for field in ('file','clean','csv'):assert (D/entry[field]).exists()
  assert entry['title']==LABELS[k] and entry['fps']==fps
  assert len(entry['hot'])==len(get(dest/'automatic_review.json')['angular']['peaks'])
 table=validate_tables(dest,entry,n)
 if live:
  for event in ('live','startup'):
   evidence=get(Q/(k+'-'+event+'.json'))
   assert evidence['clip']==receipt['file']and evidence['frames']==n and evidence['app']==receipt['app']
  assert sha(D/'Windows/NightShift/Binaries/Win64/NightShift.exe')==receipt['app']
  stored=('00_' if k=='Campaign' else '')+k+'.ahp'
  assert sha(D/'Windows/NightShift/Content/Takes'/stored)==receipt['file']
  assert sha(R/'NightShift/Content/Takes'/stored)==receipt['file']
 return dict(name=LABELS[k],frames=n,fps=fps,duration=t,pose=pose,rigFingers=joints,screen=table,fullDecode=sync['fullDecode'],blackFrames=sync['blackFrames'],viewportComparison=view,blenderTest=blender['maxMm'],firstPersonTake=receipt['file'],captureApp=receipt['app'],meshSamples=int(sum(a['tested'] for a in s['between'])),intersectingSamples=int(sum(a['hitFrames'] for a in s['between'])),playback=live)
def verify_probe():
 folder=Q/'Occlusion'
 idx=(folder/'Review.html').read_text(encoding='utf8');a=json.loads(idx.split('id="dataset">',1)[1].split('</script>',1)[0])[0]
 assert a['alternate']==1260 and get(folder/'Benchmark-sync.json')['fullDecode']
 info=validate_tables(folder,a,2520);d=get(Q/'paired.json')
 assert d['handRig']['before']['same']['hits']==51 and d['handRig']['current']['same']['hits']==113
 assert get(Q/'real.json')['current']['covered']['hits']==822
 return info
def docs():
 total=0
 for md in list(D.glob('*.md'))+list(T.glob('*/说明.md')):
  s=md.read_text(encoding='utf8');columns=0
  for i,line in enumerate(s.splitlines()):
   if line.startswith('|'):
    if columns:assert columns==line.count('|'),(md,i+1)
    columns=line.count('|')
   else:columns=0
  for url in re.findall(r'\]\(([^)]+)\)',s):
   if '://' in url:continue
   filename=unquote(url.partition('#')[0])
   if filename not in ('Checks/Release.json','SHA256SUMS.txt'):assert (md.parent/filename).exists(),filename
   total+=1
 return total
def inventory(only_check=False):
 path=D/'SHA256SUMS.txt';files=sorted(x for x in D.rglob('*') if x.is_file()and x!=path and 'Saved' not in x.relative_to(D).parts)
 if only_check:
  buf=path.read_text(encoding='utf8').splitlines();assert len(files)==len(buf)
  for line in buf:
   h,f=line.split('  ',1)
   assert sha(D/f)==h,f
 else:path.write_text('\n'.join(sha(f)+'  '+f.relative_to(D).as_posix()for f in files)+'\n',encoding='utf8')
 print('verified' if only_check else 'hashed',len(files),'files',sum(f.stat().st_size for f in files),flush=True)
def release():
 config=check_lock()
 entries=json.loads((D/'Review.html').read_text(encoding='utf8').split('id="dataset">',1)[1].split('</script>',1)[0])
 assert len(entries)==len(cases)
 ui=get(Q/'UI.json');assert len(ui['cases'])==3 and not ui['errors'] and len(ui['sizes'])>=7
 assert len(get(Q/'Occlusion/UI.json')['cases'])==1 and get(Q/'Occlusion/UI.json')['errors']==[]
 checks={k:verify_match(k,entry,True)for k,entry in zip(cases,entries)}
 probe0=verify_probe()
 assert sum(x['frames'] for x in checks.values())==43200
 assert (D/'Windows/NightShift.exe').exists()and '00_Campaign'in(D/'02_UE.cmd').read_text(encoding='ascii')
 assert 'AutoHands8' in (R.parents[1]/'05_AutoHands.cmd').read_text(encoding='ascii')
 assert (R.parents[1]/'05_AutoHands_v7.cmd').exists()
 zipfile0=D/'Source/AutoHands8-Source.zip'
 with zipfile.ZipFile(zipfile0)as z:
  assert z.testzip()is None
  for k,h in config['files'].items():
   if k.startswith('Player/'):continue
   assert hashlib.sha256(z.read('AutoHands8/'+k)).hexdigest()==h,k
  for k in z.namelist():
   if k.endswith('.py'):ast.parse(z.read(k).decode('utf-8-sig'))
   if k.endswith('.ini'):assert b'SecurityToken=' not in z.read(k)
  nsrc=len(z.namelist())
 rec=dict(version='AutoHands 8',utc=datetime.now(timezone.utc).isoformat(),pairedFrames=43200,controls=probe0,games=checks,sourceLock=sha(R/'Check/locked8.json'),lockedItems=len(config['files']),localLinks=docs(),screenWidths=ui['sizes'],sourceFiles=nsrc,sourceZip=sha(zipfile0),scope='Kinematic, playback and media integrity only. The source games are unlabelled in 3D. No motion keyframes were adjusted by hand.')
 (Q/'Release.json').write_text(json.dumps(rec,indent=2,ensure_ascii=False),encoding='utf8')
 print('PASS 43200',rec['localLinks'],flush=True)
 inventory()
if __name__=='__main__':
 if sys.argv[1]=='release':release()
 elif sys.argv[1]=='integrity':inventory(True)
 else:
  for k in sys.argv[1:]:print('CHECKED',k,verify_match(k)['intersectingSamples'],flush=True)