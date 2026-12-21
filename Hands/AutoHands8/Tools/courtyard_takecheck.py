"""Confirm the archival first run can also be opened via the alternate absolute take path."""
from courtyard_delivery import *
import cv2
command=D/'Cases/Courtyard/Play.cmd';file=command.parent/'Courtyard.ahp'
assert r'-Take="%~dp0Courtyard.ahp"' in command.read_text(encoding='ascii')
assert sha(file)==read(E/'Initial/Courtyard-run.json')['stream']
old=root/read(E/'Initial/Courtyard-run.json')['work']
where=Q/('OutlastReference-'+str(time.time_ns()))
where.mkdir();log=where/'reference.log'
tracking=dict(np.load(file.parent/'Hands.npz'))
valid=np.flatnonzero(tracking['obs'].all(1));sel=int(valid[len(valid)//2])
app=Windows/'NightShift.exe'
args=[str(app),'-game','-RenderOffscreen','-Take='+str(file),'-ReviewFrames','-ReviewGroup=Reference','-ReviewRoot='+str(where),'-ReviewStart='+str(sel),'-ReviewEnd='+str(sel+1),'-windowed','-ForceRes','-NoSplash','-NoScreenMessages','-NoTextureStreaming','-NoLiveCoding','-unattended','-nosound','-NoErrorReport',f'-abslog={log}','-ResX=1920','-ResY=1080','-BENCHMARK','-FPS=30']
code=sp.run(args,creationflags=FLAGS,cwd=app.parent,timeout=80).returncode
proof=[s for s in log.read_text(encoding='utf8',errors='replace').splitlines()if 'HANDS: loaded' in s or 'PROOF frame'in s]
assert not code and any('Cases/Courtyard/Courtyard.ahp'in l.replace(chr(92),'/')for l in proof)
receipt=pose_check(dict(np.load(old/'delivery.npz')),where/'Reference/poses.bin')
assert receipt['first']==receipt['last']==sel and receipt['peakMm']<.01
img=where/'Reference'/('%06d.jpg'%sel);assert cv2.imread(str(img)).shape[:2]==(1080,1920)
copy(img,E/'Reference81.jpg')
store(E/'Reference81.json',dict(frame=sel,readback=receipt,facts=proof))
print('INITIAL ALT TAKE PASS',sel,flush=True)
