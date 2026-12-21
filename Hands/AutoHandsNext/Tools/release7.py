"""Cross-check datasets, table rows, UE readback, video reports, scene files and paired timeline."""
from package7 import *
from stream import validate
from urllib.parse import unquote
import os
def compare_csv(folder,d):
 n=len(d['obs']);s=states(d)
 names=['thumb','index','middle','ring','little']
 want=np.stack([d['obs'],d['valid']&~d['obs'],d['secondary'],d['valid']&~(((d['uv'][:,:,0]>=0)&(d['uv'][:,:,0]<d['size'])).all(-1)),d['weak'],d['optical'],d['adaptive'],d['withheld'],d['abrupt']],-1).astype(int)
 with (folder/'finger_evidence.csv').open(encoding='utf-8-sig') as f:
  rd=csv.reader(f);hd=next(rd)
  assert len(hd)==17 and hd[12:]==[q+'_support' for q in names]
  for index,row in enumerate(rd):
   i,h=divmod(index,2)
   assert len(row)==len(hd) and int(row[0])==i and row[2]=='LR'[h]
   assert list(map(int,row[3:12]))==want[i,h].tolist()
   vals=d['tip_support'][i,h]
   assert row[12:]==[str(round(float(x),4))if d['obs'][i,h] and np.isfinite(x) else '' for x in vals]
  assert index+1==2*n
 with (folder/'tracking.csv').open(encoding='utf-8-sig') as f:
  rd=csv.reader(f);hd=next(rd)
  for index,row in enumerate(rd):
   i,h=divmod(index,2)
   assert len(row)==len(hd) and int(row[0])==i and row[2]=='LR'[h] and int(row[3])==d['obs'][i,h] and int(row[4])==d['valid'][i,h]
   assert (row[5]=='optical_motion')==d['optical'][i,h]
  assert index+1==2*n
 for a in ('events.csv','review.csv'):
  with (folder/a).open(encoding='utf-8-sig') as f:
   rd=csv.reader(f);hd=next(rd)
   for row in rd:assert len(row)==len(hd) and 0<=int(row[0])<n
 return 2*n
def check_one(k,entry,ui):
 src,rt,store,dest,path,cache=paths(k)
 a=get(dest/'summary.json');s=get(QA/(k+'-source.json'));b=get(QA/(k+'-proof.json'));syn=get(QA/(k+'-sync.json'));bl=get(QA/(k+'-blender.json'))
 h=get(QA/(k+'-viewport.json'));n=a['frames']
 assert n==(10800 if k=='Arcade' else 7200)
 assert sha(src)==s['sha256']==get(C/'active_lock.json')['game_inputs'][k]
 assert n==syn['total']==b['pose']['frames']==b['capture']['frames']==entry['n']==ui['frames']
 assert b['pose']['allFrames'] and b['pose']['bones']==66 and b['pose']['peakMm']<.1 and b['pose']['peakDeg']<.1
 assert (dest/'UE-pose.bin').stat().st_size==n*(4+28*66)
 checks=validate(dict(np.load(path/'delivery.npz')),dest/'UE-pose.bin')
 assert checks==b['pose'] and sha(dest/'UE-pose.bin')==sha(cache/k/'poses.bin')
 assert sha(store/(k+'.ahp'))==sha(dest/(k+'.ahp'))==sha(OUT/'Windows/NightShift/Content/Takes'/(k+'.ahp'))==b['capture']['file']
 assert b['capture']['app']==sha(OUT/'Windows/NightShift/Binaries/Win64/NightShift.exe')==sha(PLAYER)
 assert syn['blackFrames']==0 and syn['fullDecode'] and max(syn['maxMeanAbsoluteLumaDelta'])<6
 assert h['fast']>0 and int(np.argmax(h['meanIoU_at_offset_minus2_through_plus2']))==2
 assert len(bl['samples'])==31 and bl['maxMm']<.01 and bl['maxDeg']<.1 and bl['bones']==66
 for ext in ('.blend','.fbx','.ahp'):
  assert sha(dest/(k+ext))==sha(store/(k+ext))
 assert all((OUT/entry[q]).exists()for q in ('file','clean','csv'))
 assert entry['file']==ui['file'] and entry['title']==titles[k]==ui['title'] and ui['statusLength']==n*2
 for f,key,w,h0 in [('file','video',3840,1200),('clean','ue',2560,1440)]:
  stream=probe(OUT/entry[f]);assert stream==syn[key]
  assert stream['width']==w and stream['height']==h0 and stream['codec_name']=='h264'
  assert stream['avg_frame_rate']=='60/1' and int(stream['nb_frames'])==n and float(stream['duration'])==n/60.
 data=dict(np.load(dest/'Hands.npz'));valid=data['valid'];obs=data['obs']
 tab=np.asarray(entry['trace'])
 assert tab.shape==(n*2,6) and np.array_equal(tab[:,0].reshape(n,2),states(data))
 assert np.isfinite(data['xyz'][valid]).all() and np.isfinite(data['uv'][valid]).all()
 assert np.all(~obs|valid) and not np.any(data['optical']&obs)
 present=get(QA/(k+'-presence.json'))['count']['output']
 assert int(valid.any(1).sum())==present['anyHand']==a['playback']['anyHand']
 assert int(valid.all(1).sum())==present['both']==a['playback']['both']
 assert np.array_equal((valid&~obs).sum(0),a['shortFill'])
 assert (dest/'Play.cmd').exists()
 live=get(QA/'Running.json')[k]
 assert live['frames']==n and live['clip']==b['capture']['file'] and live['exe']==b['capture']['app']
 replay=get(QA/(k+'-determinism.json'))
 assert replay['exact'] and replay['exportSha256']==b['capture']['file'] and all(replay['identicalArrays'].values())
 assert sha(dest/'delivery-between.json')==sha(path/'delivery-between.json')
 assert len(a['between'])==8 and not any(t['hitFrames']for t in a['between'])
 assert get(dest/'delivery-between.json')['samples']==a['between']
 r=get(QA/(k+'-motion-options.json'))['Rechecked/delivery']['vsFirst']
 assert r['identicalRotationsAndVisibility'] and r['peakInternalChangeMm']<.001
 assert ui['inferred']['ok'] and ui['inferred']['total']>0
 assert sha(dest/(k+'.ahp'))==sha(R/'NightShift/Content/Takes'/(k+'.ahp'))

 print('VERIFIED',k,n,flush=True)
 return dict(frames=n,seconds=n/60,source=s['source'],sourceSha256=s['sha256'],observed=a['observed'],playback=a['playback'],handCountSample=present,pose=checks,rigidPassRepeatIdentical=True,ahp=b['capture']['file'],ueApp=b['capture']['app'],fingerTableRows=compare_csv(dest,data),reviewMarkers=len(entry['marks']),fullDecode=syn['fullDecode'],black=syn['blackFrames'],maxLumaMeanError=syn['maxMeanAbsoluteLumaDelta'],viewportCheck=h,blenderSamples=len(bl['samples']),maxBlenderRoundTripMm=bl['maxMm'],maxBlenderRoundTripDegrees=bl['maxDeg'],remainingFrameIntersections=a['intersections'],remainingSubframeIntersections=sum(r['hitFrames'] for r in a['between'] if r['offset']>0))
def verify():
 snap=get(C/'heldout_lock.json')
 assert snapshot()==snap['files']
 end=get(C/'heldout_end.json')
 assert sha(C/'heldout_lock.json')==end['software'] and sha(R/'Runs/Screen/Selected/Tracked/fusion.npz')==end['motion']
 assert sha(R/'Bench/game_audit.json')==get(C/'active_lock.json')['blind_audit']
 ss=get(QA/'session_audit.json')
 assert not any(x['seen'] for x in ss['test'].values())
 for letter in ['Original4','Fresh5']:
  summary=get(QA/(letter+'.json'))['combined']
  print(letter,[round(summary[x]['tip20'],4) for x in ('old','old_map','display')],flush=True)
  assert summary['old']['validTips']==summary['display']['validTips'] and summary['display']['tip20']>summary['old_map']['tip20']
 index=(OUT/'Review.html').read_text(encoding='utf8')
 entries=json.loads(index.split('id="dataset">',1)[1].split('</script>',1)[0])
 browser=get(QA/'UI.json');assert len(entries)==len(browser['takes'])==2 and not browser['errors'] and len(browser['viewports'])>=7
 assert all(a==b for a,b,c,d in browser['viewports']) and len(browser['deepLinks'])>=3
 cases={k:check_one(k,entries[i],browser['takes'][i]) for i,k in enumerate(titles)}
 startup=get(QA/'WindowsStartup.json')
 assert set(startup)==set(cases) and all(x['peakDifferenceMm']<.01 and x['meanColourError']<6 for x in startup.values())
 assert (OUT/'Windows/NightShift.exe').is_file() and 'through 180.0000' in (QA/'LivePlayback.txt').read_text(encoding='utf8')
 assert ('AutoHandsNext' in (R.parents[1]/'05_AutoHands.cmd').read_text(encoding='ascii'))
 assert (R.parents[1]/'05_AutoHands_v6.cmd').exists()
 trial=R/'UserRuns/20261220-185232-174e10ff/Export';u=get(QA/'user-trial-Performance-sync.json')
 assert u['total']==363 and u['fullDecode'] and not u['blackFrames']
 assert compare_csv(trial,dict(np.load(trial/'Hands.npz')))==726
 trial2=R/'UserRuns/20261220-192332-abae8234/Export'
 u2=get(QA/'contact-trial-Performance-sync.json')
 assert u2['total']==420 and u2['fullDecode'] and not u2['blackFrames']
 assert compare_csv(trial2,dict(np.load(trial2/'Hands.npz')))==840
 assert get(QA/'contact-trial-summary.json')['intersections']==0
 checks=sum(t['tested']for k in titles for t in get(OUT/'Cases'/k/'summary.json')['between'])
 assert checks==143979
 repro=get(QA/'reprojection_results.json')
 assert repro['framesPerCondition']==1080 and repro['bins']==12
 assert get(QA/'reprojection_input.json')['source']==cases['Arcade']['ahp']
 assert get(QA/'rig_mask_test.json')['current']['occluded']['hits']==632
 assert get(QA/'final_mask_test.json')['final']['covered']['hitsTotal']==629
 assert sum(get(QA/'digits.json')[k]['display']['hitsTotal']for k in ('Thumb','Index','Middle','Ring','Little'))==629
 links=0
 for md in OUT.glob('*.md'):
  width=0
  for ix,line in enumerate(md.read_text(encoding='utf8').splitlines(),1):
   if not line.startswith('|'):
    width=0
    continue
   cols=line.count('|')
   assert not width or width==cols,(md,ix,width,cols)
   width=cols
  for x in re.findall(r'\]\(([^)]+)\)',md.read_text(encoding='utf8')):
   if '://' in x:continue
   url=unquote(x.split('#')[0])
   if url not in ('Checks/Release.json','SHA256SUMS.txt'):assert (OUT/url).is_file(),url
   links+=1
 for f in ('01_AutoHands.cmd','02_UE.cmd','03_Review.cmd','04_OpenFBX.cmd','Review.html','使用说明.md','先读我.md','来源与复现.md','测试报告.md'):assert (OUT/f).is_file()
 with zipfile.ZipFile(ZIP,'r') as z:
  assert not z.testzip()
  for k in ('Tools/quality.py','Tools/pipeline.py','Tools/production.py','Tools/articulation.py','Tools/rigid.py','Tools/release_contact.py','Tools/clearance.cpp','Build/clearance.dll','Tools/studio.py','NightShift/Content/Watch/L_Ego.umap','NightShift/Content/Watch/SK_Contour.uasset','Build/skincheck7.dll','Tools/release7.py'):
   assert hashlib.sha256(z.read('AutoHandsNext/'+k)).hexdigest()==sha(R/k)
  files=len(z.namelist())
 modules='pipeline camera lens epipolar detect observe fusion guard passes rescue continuity reconstruct presence domain follow solve quality articulation clearance rigid release_contact ordering sleeve separate stabilize depth post stream'.split()
 core={name:sha(R/'Tools'/(name+'.py')) for name in modules}
 for name in modules:
  body=(R/'Tools'/(name+'.py')).read_text(encoding='utf8')
  assert not re.search(r'Arcade|BONEWORKS|Half-Life|Alyx|game_audit|\bLab\b|hdf5',body,re.I),name
 summary=dict(version='AutoHands 7',coreModules=core,utc=datetime.now(timezone.utc).isoformat(),cases=cases,pairedFrames=sum(q['frames'] for q in cases.values()),meshSamples=checks,livePlaybackSeconds=300,reviewSizes=len(browser['viewports']),uiErrors=browser['errors'],frozenFiles=len(snap['files']),finalMaskMotionSha256=end['motion'],unseenRecordedSessions=ss['test'],localDocLinks=links,trialFrames=[u['total'],u2['total']],sourceZipFiles=files,sourceZipSha256=sha(ZIP),scope='Pipeline integrity checks. Game footage is unlabelled in 3D. No shot-specific keyframing or hand correction.')
 (QA/'Release.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf8')
 print('RELEASE OK',summary['pairedFrames'],files,links,flush=True)
def ledger():
 sums=OUT/'SHA256SUMS.txt'
 items=[];size=0
 for p in sorted(OUT.rglob('*')):
  if not p.is_file() or p==sums or 'Saved' in p.relative_to(OUT).parts:continue
  items.append(sha(p)+'  '+p.relative_to(OUT).as_posix())
  size+=p.stat().st_size
 sums.write_text('\n'.join(items)+'\n',encoding='utf8')
 print('HASHES',len(items),'BYTES',size,flush=True)
if __name__=='__main__':
 if 'build' in sys.argv:
  receipts();provenance();archive()
 verify();ledger()
