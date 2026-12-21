"""Standalone release for the Outlast 210s recording. Report-only labels never enter the estimator."""
from pathlib import Path
import json,csv,os,time,sys,subprocess as sp,shutil,numpy as np,datetime as dt
from record import ROOT as R,PLAYER,FLAGS,probe,sha
from stages import step
from live8 import perform,certify
from stream import validate as pose_check
from runtime_pose8 import fk
from scipy.optimize import linear_sum_assignment
from scipy.spatial.transform import Rotation
from surface_report8 import outliers
from viewer import case,write
from validate8 import validate_tables
from badges import states
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def store(p,data):
 p.parent.mkdir(exist_ok=True,parents=True);p.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
def copy(p,q):
 q.parent.mkdir(exist_ok=True,parents=True)
 if p.resolve()==q.resolve():return
 if not q.is_file()or p.stat().st_size!=q.stat().st_size or sha(p)!=sha(q):shutil.copy2(p,q)
def writecmd(p,body):
 p.parent.mkdir(exist_ok=True,parents=True)
 p.write_bytes(('@echo off\r\n'+body.strip().replace('\n','\r\n')+'\r\n').encode('ascii'))
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat()
def run(*args):
 sp.run(list(map(str,args)),check=True,creationflags=FLAGS)
def table(p,fieldnames,rows):
 with p.open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f);w.writerow(fieldnames.split());w.writerows(rows)
D=Path((R/'Outlast.txt').read_text(encoding='utf8').strip())
root=R/'Full/Courtyard';Q=R/'Check';base=R/'Bench';src=R/'Data/Courtyard.mp4'
C=D/'Clips';T=D/'Cases/Courtyard';E=D/'Checks';B=Q/'OutlastUE';Windows=D/'Windows'
receipt=Q/'Courtyard-run.json'
if (Q/'Courtyard-field.json').exists():
 receipt=Q/'Courtyard-field.json';T=D/'Cases/Foreground'
for a in (C,T,E):a.mkdir(exist_ok=True,parents=True)
def work():
 check=read(receipt)
 p=root/check['work']
 assert sha(T/'Courtyard.ahp')==check['stream']and sha(p/'delivery.npz')==check['poses']and sha(T/'Hands.npz')==check['hands']
 return p
def asset_copy():
 base=R/'Player/Windows'
 for src0 in base.rglob('*'):
  key=src0.relative_to(base)
  if not src0.is_file()or any(q in key.parts for q in ('Saved','Takes'))or src0.name.startswith('Manifest_'):continue
  copy(src0,Windows/key)
 assert sha(Windows/'NightShift/Binaries/Win64/NightShift.exe')==sha(PLAYER)
 assert (Windows/'NightShift.exe').exists()
 # All launchers in this directory use just the new non-VR recording.
 writecmd(D/'01_Review.cmd','start "" "%~dp0Review.html"')
 writecmd(D/'02_UE.cmd',r'start "" "%~dp0Windows\NightShift.exe" -game -Take=Courtyard -LoopReel -Info -windowed -ResX=1920 -ResY=1080 -NoSplash -NoScreenMessages')
 writecmd(D/'03_OpenFBX.cmd','call "'+str(R/'OpenFBX.cmd')+r'" "%~dp0Cases\Courtyard\Courtyard.fbx"')
 copy(Q/'Courtyard-interval.json',E/'interval.json');copy(Q/'Courtyard-source.json',E/'source.json')
 copy(R/'Sources/Generalization-verified.json',E/'recording.json')
 copy(Q/'locked8.json',E/'model.json');copy(Q/'extension_lock.json',E/'extensions.json')
 for name in ('marks','config','spot-lock','scenes'):copy(Q/('Courtyard-'+name+'.json'),E/(name+'.json'))
 for file in ['Courtyard-marks.txt','Courtyard-ids.json','Courtyard-spots.json']:copy(base0(file),E/file)
 for k in range(11):copy(R/'Review'/('ExtraSheet-'+str(k)+'.jpg'),E/'Source'/('%02d.jpg'%(k+1)))
 print('DEPLOYED',D,flush=True)
def base0(name):return R/'Bench'/name
def install():
 work();copy(T/'Courtyard.ahp',Windows/'NightShift/Content/Takes/Courtyard.ahp')
 copy(receipt,E/'run.json');copy(root/'measured.json',E/'inference.json')
 copy(root/'input-rgb.json',E/'input.json')
 print('ONLY TAKE',list((Windows/'NightShift/Content/Takes').glob('*.ahp')),flush=True)
def capture():
 w=work();install()
 assert sha(src)==read(E/'source.json')['sha256']
 res=perform(src,w,T,B,C,'Courtyard','THE OUTLAST TRIALS  /  30 fps',check=False)
 (Q/'OutlastUE-path.txt').write_text(str(res))
 print('CAPTURE COMPLETE',res,flush=True)
def certify_video():
 w=work();where=Path((Q/'OutlastUE-path.txt').read_text())
 certify(src,w,T,where,C,'Courtyard')
 for suf in ('-proof.json','-viewport.csv','-viewport.json','-luma.csv'):copy(where/('Courtyard'+suf),E/('Courtyard'+suf))
 copy(C/'Courtyard-sync.json',E/'Courtyard-sync.json')
 check=read(E/'Courtyard-proof.json')
 p=pose_check(dict(np.load(w/'delivery.npz')),T/'UE-pose.bin')
 assert p==check['pose']and p['allFrames'] and p['frames']==6300 and p['peakMm']<.01 and p['peakDeg']<.01
 assert check['capture']['input']==sha(src)and check['capture']['evidence']==sha(T/'Hands.npz')and check['capture']['app']==sha(PLAYER)
 assert check['capture']['file']==sha(T/'Courtyard.ahp')and check['jpegs']==6300
 y=fk(T/'UE-pose.bin');ok=np.load(T/'Hands.npz')['valid'];z=np.load(T/'RigTargets.npz')['cm']
 diff=np.linalg.norm(y[ok]-z[ok],axis=-1)*10;peak=float(diff.max(initial=0))
 assert np.isfinite(y).all() and peak<.01
 store(E/'rig-readback.json',dict(totalFrames=len(y),poseStream=sha(T/'UE-pose.bin'),visibleHandFrames=int(ok.sum()),joints=int(ok.sum()*21),tips=int(ok.sum()*5),peakJointDifferenceMm=peak))
 print('FULL DECODE PASSED',len(y),peak,flush=True)
def live():
 w=work();game=Windows/'NightShift.exe';file=Windows/'NightShift/Content/Takes/Courtyard.ahp'
 assert sha(file)==sha(T/'Courtyard.ahp')
 exe=Windows/'NightShift/Binaries/Win64/NightShift.exe';assert sha(exe)==sha(PLAYER)
 log=R/'Logs/Outlast-realtime.log'
 args=[str(game),'-game','-RenderOffscreen','-Take=Courtyard','-windowed','-ForceRes','-NoSplash','-NoScreenMessages','-NoTextureStreaming','-NoLiveCoding','-unattended','-nosound','-NoErrorReport',f'-abslog={log}','-AutoCheck','-ExecCmds=t.MaxFPS 60','-ResX=1920','-ResY=1080']
 start=time.time()
 result=sp.run(args,cwd=game.parent,creationflags=FLAGS,timeout=375)
 lines=log.read_text(encoding='utf8',errors='replace').splitlines()
 proof=[x for x in lines if any(t in x for t in ('HANDS: loaded','HANDS: played','LogExit: Exiting.','t.MaxFPS ='))]
 print('PLAYBACK',proof,flush=True)
 assert result.returncode==0 and any('Content/Takes/Courtyard.ahp'in x.replace(chr(92),'/')and '6300 frames'in x for x in proof)
 assert any('through 210.0000'in x for x in proof) and any('LogExit: Exiting.'in x for x in proof)
 store(E/'realtime.json',dict(utc=stamp(),exe=sha(exe),stream=sha(file),exitCode=result.returncode,wallSeconds=round(time.time()-start,2),facts=proof))

if __name__=='__main__':
 for op in sys.argv[1:]:dict(assets=asset_copy,video=capture,decode=certify_video,play=live,install=install)[op]()
