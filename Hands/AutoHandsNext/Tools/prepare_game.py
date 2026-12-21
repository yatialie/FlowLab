"""Make full-rate RGB-only extracts at exact input PTS. No shot selection within a test range."""
from record import *
R=ROOT
sources={
 'Arcade':('BW1original.mp4',2265,180,'https://archive.org/details/boneworks-2','Boneworks 1.mp4'),
 'Lab':('2020-03-23.mkv',1930,120,'https://archive.org/details/2020-03-23-half-life-alyx-htc-vive-my-first-time-playing-part-1','2020-03-24 02-25-03.mkv')}
def convert(tag):
 name,left,duration,url,source=sources[tag];src=R/'Data'/name;p=R/'Data'/(tag+'.mp4')
 expected=60*duration
 if tag=='Lab':
  it=next(d for d in json.loads(next((R/'Data').glob('2020-03-23*.json')).read_text(encoding='utf8'))['files'] if d['name'].endswith('.mkv'))
  import zlib
  v=0
  with src.open('rb') as f:
   for piece in iter(lambda:f.read(1048576),b''):v=zlib.crc32(piece,v)
  assert src.stat().st_size==int(it['size']) and ('%08x'%v)==it['crc32']
 else:
  idx=set(json.loads(src.with_suffix('.json').read_text()))
  assert set(range(414,454))<=idx,'Missing source ranges'
 print('EXTRACT',name,left,duration)
 # Only temporal resampling is CFR conversion at 60Hz using real PTS. Frame geometry remains untouched.
 cmd=['ffmpeg','-nostdin','-y','-loglevel','error','-xerror','-ss',str(left-2),'-threads','5','-i',str(src),'-ss','2','-map','0:v:0','-an','-sn','-filter_threads','2','-vf','fps=fps=60:round=near','-frames:v',str(expected),'-pix_fmt','yuv420p','-c:v','libx264','-threads','6','-preset','veryfast','-crf','13','-g','60','-movflags','+faststart',str(p)]
 sp.run(cmd,check=True)
 data=probe(p)
 assert data['width']==1920 and data['height']==1080 and int(data['nb_frames'])==expected,(tag,data)
 data.update(offsetSeconds=left,sampledSeconds=duration,source=url,original=source,sha256=sha(p))
 (R/'Check'/(tag+'-source.json')).write_text(json.dumps(data,indent=2))
 print('READY',tag,data)
if __name__=='__main__':
 for t in sys.argv[1:]:convert(t)
