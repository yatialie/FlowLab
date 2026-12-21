"""Reserve a different ordinary mouse/controller title for a non-overlapping final generalization test."""
from record import ROOT as R,sha,probe,FLAGS
from pathlib import Path
from datetime import datetime,timezone
import json,sys,subprocess as sp
from surveyextra8 import survey
source=R/'Sources/Generalization.mp4';out=R/'Data/Courtyard.mp4';check=R/'Check';folder=R/'Full/Courtyard'
def now():return datetime.now(timezone.utc).isoformat()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def transcode():
 ref=read(R/'Sources/Generalization-verified.json')
 assert sha(source)==ref['sha256']
 plan=check/'Courtyard-interval.json'
 if not plan.exists():
  plan.write_text(json.dumps(dict(time=now(),source=ref['source'],rating='No VR. A separate title and no gameplay from the campaign test.',input=ref['sha256'],start=130,seconds=210,fps=30,first=15,stride=30,policy='Uninterrupted 02:10 through 05:40 gameplay. Includes intervals without hands and motion blur. Select before inference. Count the visible local player hands on source-only images at each half second from 0.5 through 209.5 (one per second). Exclude unidentifiable slivers. No manual pose touches. Use geometric comparisons only where identified.'),indent=2))
 job=read(plan);n=job['fps']*job['seconds']
 if not out.exists():
  tmp=out.with_suffix('.writing.mp4')
  sp.run(['ffmpeg','-v','error','-nostdin','-xerror','-y','-ss',str(job['start']-2),'-threads','3','-i',str(source),'-ss','2','-filter_threads','2','-map','0:v:0','-vf','fps=fps=30:round=near,setsar=1','-frames:v',str(n),'-an','-sn','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-threads','4','-crf','15','-maxrate','18M','-bufsize','36M','-g','30','-movflags','+faststart',str(tmp)],creationflags=FLAGS,check=True)
  tmp.replace(out)
 m=probe(out,True)
 assert [int(m['nb_frames']),int(m['nb_read_frames']),m['avg_frame_rate'],m['width'],m['height']]==[n,n,'30/1',1920,1080]
 m.update(original=ref['filename'],offsetSeconds=job['start'],sampledSeconds=job['seconds'],source=ref['source'],credit=ref['credit'],license=ref['license'],sha256=sha(out),verifiedRecordingSha256=ref['sha256'])
 (check/'Courtyard-source.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf8')
 print('HOLDOUT INPUT',m,flush=True)
 pts=list(range(job['first'],n,job['stride']))
 (R/'Bench/Courtyard-ids.json').write_text(json.dumps(pts));assert len(pts)==210
def images():
 survey(out,'ExtraSheet',.5,1.,210,372,4,5)
def seal():
 # These marks are for evaluation only. They are text counts, never keypoint edits.
 q=R/'Bench/Courtyard-marks.txt'
 assert not (folder/'ahead.npz').exists()
 labels=q.read_text().split()
 assert len(labels)==210 and set(labels)<=set('012X')
 stats=dict(lockedAt=now(),interval=sha(check/'Courtyard-interval.json'),grid=sha(R/'Bench/Courtyard-ids.json'),marks=sha(q),source=sha(out),totals={k:labels.count(k)for k in '012X'},description='Source-only hand-count evaluation. No measured positions or hand count available to inference.')
 p=check/'Courtyard-marks.json';assert not p.exists()
 p.write_text(json.dumps(stats,indent=2));print(stats)
if __name__=='__main__':
 for op in sys.argv[1:]:dict(prepare=transcode,sheets=images,mark=seal)[op]()
