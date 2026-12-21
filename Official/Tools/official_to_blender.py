"""Convert a FlowHMR single-person NPZ or process a new fixed-camera video with FlowHMR, then open Manny."""
import os,sys,subprocess as sp,json,hashlib,time
from pathlib import Path
L=Path('C:/FlowLab/Official')
bl=Path(os.environ['LOCALAPPDATA'])/'BlenderPortable/blender-4.5.17-windows-x64/blender.exe'
os.environ.update(BLENDER_USER_RESOURCES=str(L.parent/'BlenderUser'),PYTHONUTF8='1')
file=Path(sys.argv[1]).resolve()
assert file.is_file() and file.suffix.lower() in ('.mp4','.avi','.mkv','.mov','.webm','.m4v','.npz')
if file.suffix.lower()!='.npz':
 digest=hashlib.sha256(file.read_bytes()).hexdigest()[:12]
 sp.run([sys.executable,'-u',str(L/'Tools/refine.py'),str(file)],cwd=L.parent/'FlowHMR',check=True)
 reports=list((L/'Takes').glob('*/'+digest+'/*/capture.json'))
 file=Path(json.loads(max(reports,key=lambda p:p.stat().st_mtime).read_text())['output'])
name='Clip_'+time.strftime('%Y%m%d_%H%M%S')+'_'+str(os.getpid())
sp.run([str(bl),'-b','--python-exit-code','1','-P',str(L/'Tools/retarget.py'),'--',str(file),name],check=True)
target=L/'Results'/name/(name+'.blend')
assert target.is_file()
print(target)
sp.Popen([str(bl),str(target)])
