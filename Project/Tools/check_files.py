"""Read-only checks of the moved data and the paths a new local session will use."""
from inventory import *
import urllib.parse as urls,re,subprocess as sp,shutil
def check_manifests():
 result={}
 for name in ('NightShift-06','NightShift-07','NightShift-FOV','NightShift-Outlast'):
  root=F/'Deliveries'/name;file=root/'SHA256SUMS.txt'
  rows=file.read_text(encoding='utf-8-sig').splitlines()
  def test(row):
   sha,path=row[:64],row[64:].lstrip(' *')
   p=(root/path).resolve()
   assert root in p.parents and len(sha)==64
   return (path if (not p.is_file()or digest(p)!=sha.lower())else None)
  with ThreadPoolExecutor(max_workers=3)as pool:bad=[x for x in pool.map(test,rows)if x]
  result[name]=dict(listed=len(rows),changedOrMissing=bad)
  print('Old checksums',name,len(rows),'mismatch',len(bad),bad[:4],flush=True)
 save(D/'checksums.json',dict(time=now(),details=result))
 return result
def quick():
 checks={}
 for f in (P/'History/Pointers').rglob('*.txt'):
  name=f.relative_to(P/'History/Pointers');new=Path(read(F/name));old=Path(read(f))
  assert new.exists() and (F/'Deliveries') in new.parents,new
  checks[name.as_posix()]=dict(file=str(new),legacy=old.exists() and old.samefile(new))
 assert len(checks)==8
 critical=['项目开发总计划书.md','Project/VersionControl.md','Project/Tools/check_repo.py','01_FlowHMR.cmd','05_AutoHands.cmd','06_AutoHands81.cmd','07_AutoHands82.cmd','08_LensLab.cmd','00_Project.cmd','Project.html','AGENTS.md','README.md','Hands/AutoHands8/Tools/near_game82.py','Hands/AutoHands8/Tools/egofield82.py','Hands/AutoHands8/Tools/solve82.py','Hands/LensLab/Stage/NightShift.uproject','Hands/LensLab/Stage/Content/Watch/L_Ego.umap','Hands/LensLab/Stage/Binaries/Win64/UnrealEditor-NightShift.dll','Hands/LensLab/Scripts/scoring.py','Hands/LensLab/Scripts/same.py','Hands/AutoHands8/Player/Windows/NightShift.exe','Hands/AutoHands8/NightShift/NightShift.uproject','Hands/AutoHands8/Models/bind12239.npz','Hands/AutoHands8/Assets/Contour8.blend','FlowHMR/FlowHMR.exe','FlowHMR/runtime/python.exe','UE/FlowStage.uproject','Hands/AutoHands8/RunNear.cmd','Hands/AutoHands8/AutoHands.cmd','Hands/AutoHandsNext/AutoHands.cmd','Hands/AutoHands/AutoHands.cmd','Hands/LensLab/QA/Rifle110-same.src','Hands/LensLab/Reference/Rifle.src']
 for s in critical:
  assert (F/s).is_file() and (F/s).stat().st_size>0,s
 local=Path(os.environ['LOCALAPPDATA'])
 dep={'Blender':local/'BlenderPortable/blender-4.5.17-windows-x64/blender.exe','UE5.9':Path('C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe'),'ffmpeg':Path(shutil.which('ffmpeg')or 'missing'),'ffprobe':Path(shutil.which('ffprobe')or 'missing')}
 for t in dep.values():assert t.is_file(),t
 pages=[F/'项目开发总计划书.md',F/'Project.html',F/'README.md',F/'AGENTS.md',*P.glob('*.md'),*(P/'Next').rglob('*.md')]
 num=0
 for p in pages:
  doc=read(p)
  matches=re.findall(r'(?:src|href)="([^"]+)"',doc) if p.suffix=='.html'else re.findall(r'\]\(([^)]+)\)',doc)
  for link in matches:
   if '://'in link or link.startswith('#'):continue
   dest=p.parent/urls.unquote(link.partition('#')[0])
   if dest.resolve()!=D/'paths.json':assert dest.exists(),(p,dest)
   num+=1
 data=dict(time=now(),checkedFiles=len(critical),pointers=checks,links=num,deps={k:str(v)for k,v in dep.items()},allLegacy=all(x['legacy']for x in checks.values()))
 save(D/'paths.json',data)
 print('Ready',len(critical),'required files,',num,'links,',len(checks),'pointers. Compatibility',data['allLegacy'])
if __name__=='__main__':
 if '--checksums'in sys.argv:check_manifests()
 else:quick()
