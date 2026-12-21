"""Build a local editable snapshot. External model weights, full source recordings and user inputs are excluded."""
from pathlib import Path
import ast,json,re,zipfile,sys,os
from stages import R
from record import sha
from freeze8 import verify
D=Path((R/'Release.txt').read_text(encoding='utf8').strip())
def select():
 locked=verify()['files']
 modules={Path(k).stem for k in locked if k.startswith('Tools/') and k.endswith('.py')}
 modules.update('studio pipeline motion_review8 engine8 record live8 badges viewer viewport reopen roundtrip stage materials environment rig freeze8 skin_measure skin8 enhance_skin surface_train synth8 observe_sim fit_bind8 diagnostic8 guardrails8 compare_presence8 benchmarks8 runtime_pose8 screen_check8 audit_real8 diagnose8 surface_report8 look8 campaign8 get_game8 reel8 obstruction8 install8 cache8 landSheet play_8 probe_page archive8 validate8'.split())
 modules-=set(['diagnostic8'])
 optional='release_docs8 exports8 dispatch8 final8 reserve8 compare_versions8 identity8 identity_report8 contact_diagnostic contact_learning proof_visibility8'.split()
 modules.update(k for k in optional if (R/'Tools'/(k+'.py')).is_file())
 local={f.stem for f in (R/'Tools').glob('*.py')}
 assert not modules-local,modules-local
 scanned=set()
 while modules-scanned:
  name=next(iter(modules-scanned));p=R/'Tools'/(name+'.py')
  src=p.read_text(encoding='utf8');tree=ast.parse(src)
  for node in ast.walk(tree):
   if isinstance(node,ast.ImportFrom)and node.module in local:modules.add(node.module)
   if isinstance(node,ast.Import):
    modules.update(v.name for v in node.names if v.name in local)
   if isinstance(node,ast.Call)and isinstance(node.func,ast.Name)and node.func.id=='step'and node.args and isinstance(node.args[0],ast.Constant)and node.args[0].value in local:
    modules.add(node.args[0].value)
  scanned.add(name)
 picks={R/'Tools'/(k+'.py')for k in modules}
 picks.update(R/k for k in locked if not k.startswith('Player/'))
 picks.update([R/f for f in ['Tools/review.html','Tools/clearance.cpp','Tools/skincheck.cpp','AutoHands.cmd','OpenFBX.cmd','RunCLI.cmd','使用说明.md','NightShift/NightShift.uproject','Assets/anatomic.npy','Assets/elastic.npy','Assets/align.npz','Assets/bones.json','Models/bind12239.json','Models/sequence.json','Build/compile.ps1','Build/clearance.ps1','Build/editor8.ps1','Build/ship.ps1','Check/UI/verify8.cjs']])
 for folder in ('NightShift/Config','NightShift/Source','NightShift/Content/Takes','NightShift/Content/Watch'):
  for p in (R/folder).rglob('*'):
   if p.is_file()and p.name not in ('SK_Contour_Skeleton.uasset','SK_Contour.uasset'):picks.add(p)
 for f in ['UnrealEditor-NightShift.dll','UnrealEditor.modules','UnrealEditor.uclasses']:
  picks.add(R/'NightShift/Binaries/Win64'/f)
 assert all(p.is_file()for p in picks),[str(p)for p in picks if not p.is_file()]
 return sorted(picks)
def archive():
 path=D/'Source/AutoHands8-Source.zip';temp=path.with_suffix('.write')
 files=select()
 with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=4)as z:
  for f in files:
   key='AutoHands8/'+f.relative_to(R).as_posix()
   if f.suffix.lower()=='.ini':
    body=f.read_text(encoding='utf-8-sig')
    z.writestr(key,'\n'.join(s for s in body.splitlines()if not re.match(r'\s*SecurityToken\s*=',s,re.I))+'\n')
   else:z.write(f,key)
  for x in ('NOTICE','LICENSE','WEIGHTS_LICENSE','THIRD_PARTY_NOTICES.md'):z.write(R.parent/'FAH-main'/x,'Licenses/FAH/'+x)
  for f in ['Release.txt','Gallery.txt']:z.write(R/f,'AutoHands8/'+f)
  for f in ('来源与复现.md','测试报告.md','先读我.md'):
   if (D/f).exists():z.write(D/f,f)
 with zipfile.ZipFile(temp)as z:
  assert z.testzip()is None
  print('SOURCE',len(z.namelist()),temp.stat().st_size,flush=True)
 temp.replace(path)
if __name__=='__main__':
 if 'inspect' in sys.argv:print('SELECTED',len(select()))
 else:archive()