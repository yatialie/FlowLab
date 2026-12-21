"""Read back the local media, packed UE executable, QA results and relative paths.
Exit with failure on missing proof or a mismatched source/executable/pose stream."""
from handoff import *
from record import probe
from struct import unpack
import urllib.parse
def verify_files():
 exe=OUT/'Player/Windows/NightShift/Binaries/Win64/NightShift.exe';proof=OUT/'Checks'
 assert sha(exe)==sha(PLAYER)
 page=(OUT/'Review.html').read_text(encoding='utf8')
 body=json.loads(page.split('id="dataset">')[1].split('</script>')[0])
 assert len(body)==len(keys)
 report={};decodes=0
 for k,ui in zip(keys,body):
  d=OUT/'Cases'/k;src=d/(k+'.ahp');target=OUT/'Player/Windows/NightShift/Content/Takes'/src.name
  summary=read(d/'summary.json');sync=read(proof/(k+'-sync.json'));p=read(proof/(k+'-proof.json'))
  assert sha(src)==sha(target)==p['capture']['file'],k
  assert p['capture']['app']==sha(exe),k
  with src.open('rb') as f:
   magic,rev,n,bones,fps,fov,aspect,q=unpack('<4siiiffff',f.read(32))
   assert magic==b'AHP1' and rev==1 and src.stat().st_size==32*(bones+1)+n*(28*bones+4)
  assert p['pose']['allFrames'] and p['pose']['frames']==n and p['pose']['bones']==66
  assert p['pose']['peakMm']<.1 and p['pose']['peakDeg']<.1
  assert sync['total']==n==summary['frames']==ui['n']
  assert sync['blackFrames']==0 and sync['fullDecode'] and max(sync['maxMeanAbsoluteLumaDelta'])<6
  assert ui['file'].endswith(k+'-Compare.mp4') and ui['clean'].endswith(k+'-UE.mp4')
  assert len(ui['trace'])==2*n and len(ui['marks'])==summary['review']
  if k!='Crochet':assert len(ui['ref']['frameStats'])==n
  for key in ['file','clean']:
   file=OUT/ui[key];assert file.exists()
   info=probe(file)
   assert int(info['nb_frames'])==n and info['codec_name']=='h264'
   assert int(info['width'])==(3840 if key=='file' else 2560) and int(info['height'])==(1200 if key=='file' else 1440)
   assert abs(float(info['duration'])-n/fps)<.04
  for name in ['review.csv','tracking.csv','Hands.npz','events.csv','Play.cmd',k+'.blend',k+'.fbx']:
   assert (d/name).stat().st_size>0,(k,name)
  blend=read(proof/(k+'-blender.json'));assert blend['maxMm']<.1 and blend['maxDeg']<.2,(k,blend)
  report[k]=dict(n=n,fps=fps,fov=fov,seen=summary['observed'],gap=summary['shortFill'],unresolved=summary['unresolved'],marks=len(ui['marks']),cross=summary['intersections'],between=sum(x['hitFrames'] for x in summary['between'] if x['offset']>0),ueMaxMm=p['pose']['peakMm'],ueMaxDegrees=p['pose']['peakDeg'],blenderMaxMm=blend['maxMm'],qcMeanLumaDiffMax=max(sync['maxMeanAbsoluteLumaDelta']))
  decodes+=n
  print('VERIFIED',k,n,len(ui['marks']),flush=True)
 for md in OUT.glob('*.md'):
  for path in re.findall(r'\]\(([^)]+)\)',md.read_text(encoding='utf8')):
   if not path.startswith(('https://','http://','#')):assert (OUT/urllib.parse.unquote(path)).exists(),(md.name,path)
 archive=OUT/'Tool/AutoHands-Source.zip'
 with zipfile.ZipFile(archive) as z:assert z.testzip() is None
 (proof/'Release.json').write_text(json.dumps(dict(frames=decodes,records=report),indent=2))
 print('All checked',decodes)
def inventory():
 files=sorted([p for p in OUT.rglob('*') if p.is_file() and 'Saved' not in p.parts and p.name!='SHA256SUMS.txt'])
 target=OUT/'SHA256SUMS.txt'
 with target.open('w',encoding='utf8') as f:
  for p in files:f.write(sha(p)+'  '+p.relative_to(OUT).as_posix()+'\n')
 print('INVENTORY',len(files),sum(f.stat().st_size for f in files))
if __name__=='__main__':
 import re
 verify_files();inventory()