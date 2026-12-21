from pathlib import Path
import hashlib,zipfile,sys,shutil
d=Path(__file__).resolve().parents[1];s=d/'Delivery/NightShift';dest=Path(sys.argv[1])
files=[*s.glob('*.cmd'),s/'NightShift.uproject',s/'操作说明.md']
for key in ['Config','Source','Content','Binaries']:
 files+=[f for f in (s/key).rglob('*') if f.is_file() and not f.name.endswith('.pdb') and f.suffix not in ['.log','.bak']]
for f in sorted(files):
 p=dest/f.relative_to(s.parent);p.parent.mkdir(exist_ok=True,parents=True)
 if f.suffix=='.cmd':p.write_bytes(f.read_text(encoding='utf8').replace('\r','').replace('\n','\r\n').encode('ascii'))
 elif f.name=='DefaultEngine.ini':p.write_text(f.read_text().split('[/Script/AndroidFileServerEditor')[0].rstrip()+'\n\n[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]\nbEnablePlugin=False\n')
 else:shutil.copy2(f,p);assert hashlib.sha256(f.read_bytes()).digest()==hashlib.sha256(p.read_bytes()).digest()
zfile=dest/'NightShift02-UE59.zip'
with zipfile.ZipFile(zfile,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for f in files:z.write(dest/f.relative_to(s.parent),f.relative_to(s.parent))
with zipfile.ZipFile(zfile) as z:
 assert z.testzip()==None
 print('ZIP OK',len(files),zfile.stat().st_size)
for f,n in [(d/'Review/clearance.csv','Lamp.csv'),(d/'Key/Review/Contacts.csv','Key.csv'),(d/'Key/Logs/contact_check.log','Key-check.txt'),(d/'Logs/audit.log','Lamp-check.txt')]:
 t=dest/'Checks'/n;t.parent.mkdir(exist_ok=True);shutil.copy2(f,t)
