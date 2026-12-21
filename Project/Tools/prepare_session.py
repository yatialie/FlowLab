"""Prepare one independent Near 8.2 code copy for a named conversation. Default is a read-only preview."""
from baseline import ROOT,V,INDEX,SNAP,read,expect,sha
from pathlib import Path
import argparse,json,zipfile,shutil,re,datetime as dt,os,subprocess,sys
def main():
 p=argparse.ArgumentParser(description='Plan or create a local AutoHands 8.2 sandbox. Never replaces existing work.')
 p.add_argument('name',help='Unique ASCII tag e.g. A01, B01, C01, Occlusion2')
 p.add_argument('--create',action='store_true',help='Materialize a new directory. Without this flag no files are written.')
 p.add_argument('--no-player',action='store_true',help='For inference and Blender only. Pass --no-video to RunNear.cmd.')
 args=p.parse_args()
 if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,31}',args.name):p.error('Use 1 to 32 letters, digits, underscores or hyphens starting with a letter.')
 home=ROOT/'Hands'
 if home.resolve()!=home or home.lstat().st_file_attributes&1024:p.error('Unexpected Hands directory')
 dest=home/('Dev_'+args.name)
 if os.path.lexists(dest):p.error('Directory already in use. Continue in that directory or select another name.')
 info=read(INDEX);expect(SNAP,info['snapshot'])
 source=info['source'];deps=info['dependencies']+([]if args.no_player else info['player'])
 selected=source+deps
 if len(set(selected))!=len(selected):raise ValueError('Conflicting destinations')
 prefix='Hands/AutoHands8/'
 expected={name:info['files'][prefix+name]for name in selected}
 for name in selected:
  if not re.fullmatch('[A-Za-z0-9_./+ -]+',name)or '..'in Path(name).parts or dest not in (dest/name).resolve().parents:raise ValueError('Invalid path')
 for name in deps:expect(V/name,expected[name])
 with zipfile.ZipFile(SNAP) as z:
  need=sum(z.getinfo(prefix+x).file_size for x in source)+sum((V/x).stat().st_size for x in deps)
  print('Plan',dest,len(selected),'files',round(need/1024**2,1),'MiB')
  if not args.create:return
  if shutil.disk_usage(home).free<=need:raise OSError('Not enough free space')
  dest.mkdir(exist_ok=False)
  for name in selected:
   file=dest/name
   file.parent.mkdir(parents=True,exist_ok=True)
   if name in source:
    with file.open('xb')as out:out.write(z.read(prefix+name))
   else:shutil.copy2(V/name,file)
   expect(file,expected[name])
 (dest/'UserRuns').mkdir()
 if not args.no_player:(dest/'Player/Windows/NightShift/Content/Takes').mkdir(exist_ok=True)
 receipt=dict(created=dt.datetime.now().astimezone().isoformat(),tag=args.name,fromArchive=info['snapshot'],mode='inference-only'if args.no_player else'full',files=expected)
 (dest/'BASELINE.json').write_text(json.dumps(receipt,indent=1),encoding='utf8')
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4',AUTO_DEVICE='cpu')
 subprocess.run([sys.executable,'-B',str(dest/'Tools/near_game82.py'),'--help'],cwd=dest,env=env,check=True)
 print('Ready',dest,'Use this folder for code edits and its UserRuns for new results.')
if __name__=='__main__':main()
