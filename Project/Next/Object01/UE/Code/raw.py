"""Unmodified AHP1 over the installed 8.2 real UE player. Inputs and outputs isolated."""
from pathlib import Path
import argparse,hashlib,struct,subprocess as sp,json,shutil,time
ROOT=Path(__file__).resolve().parents[5]
p=argparse.ArgumentParser()
p.add_argument('job',help='S1-A, S1-B, S1-C or S1-Torch')
p.add_argument('--run',default='Raw01')
p.add_argument('--ahp',type=Path)
p.add_argument('--height',type=int,default=1080)
a=p.parse_args()
job=ROOT/'Results/Object01/Capture'/a.job
out=ROOT/'Results/Object01/UE'/a.run/a.job
if a.ahp:ahp=a.ahp.resolve(strict=True)
else:
    ahp,=job.glob('UserRuns/Near-*/Export/Performance.ahp')
src=job/'input.mp4'
exe=ROOT/'Hands/AutoHands8/Player/Windows/NightShift/Binaries/Win64/NightShift.exe'
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
with ahp.open('rb') as f:magic,ver,n,bones,fps,hfov,aspect,pad=struct.unpack('<4s3i4f',f.read(32))
assert magic==b'AHP1' and bones==66 and ver==1
out.mkdir(parents=True,exist_ok=False)
for file in [src,exe,ahp]: assert file.is_file()
flags=0x08000000
args=[exe,'-game','-ReviewFrames',f'-Take={ahp}',f'-ReviewRoot={out}','-ReviewGroup=UE','-ReviewStart=0',f'-ReviewEnd={n}','-ReviewStride=1','-BENCHMARK',f'-FPS={fps:.7f}','-BENCHMARKSECONDS=300','-RenderOffscreen','-ForceRes','-ResX=1920','-ResY=1080','-windowed','-NoSplash','-NoScreenMessages','-NoTextureStreaming','-NoLiveCoding','-nosound','-unattended','-NoErrorReport',f'-UserDir={out}/User',f'-abslog={out}/engine.log']
args=[f'-ResY={a.height}' if opt=='-ResY=1080' else opt for opt in args]
print('UE',a.job,ahp,n,fps,'=>',out,flush=True)
sp.run(args,creationflags=flags,cwd=exe.parent,check=True,timeout=360)
assert len(list((out/'UE').glob('*.jpg')))==n
assert (out/'UE/poses.bin').stat().st_size==(4+28*bones)*n
sp.run(['ffmpeg','-hide_banner','-loglevel','error','-n','-framerate',str(fps),'-i',out/'UE/%06d.jpg','-frames:v',str(n),'-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-an','-movflags','+faststart',out/'UE.mp4'],creationflags=flags,check=True)
for v in (src,out/'UE.mp4'):
    cnt=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames,avg_frame_rate','-of','json',v],creationflags=flags))['streams'][0]
    from fractions import Fraction
    assert int(cnt['nb_frames'])==n and abs(float(Fraction(cnt['avg_frame_rate']))-fps)<.001
proof=dict(frames=n,fps=fps,hfov=hfov,sha256={str(x.relative_to(ROOT)):sha(x) for x in (src,exe,ahp,out/'UE/poses.bin',out/'UE.mp4')})
(out/'Verified.json').write_text(json.dumps(proof,indent=2),'utf8')
print(out/'UE.mp4',flush=True)

