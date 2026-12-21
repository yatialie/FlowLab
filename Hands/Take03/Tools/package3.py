from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import os,sys,numpy as np,hashlib,json,subprocess as sp,shutil
O=Path(sys.argv[1]);D=Path(__file__).resolve().parents[1];P=O/'NightShift'
checks=O/'Checks';checks.mkdir(exist_ok=True)
files=[*P.glob('*.cmd'),P/'NightShift.uproject',P/'使用说明.md']
for folder in ('Binaries','Source','Config','Content'):
 files.extend([p for p in (P/folder).rglob('*') if p.is_file() and p.suffix.lower() not in ('.pdb','.log','.bak')])
zipfile=O/'NightShift03-UE59.zip'
with ZipFile(zipfile,'w',ZIP_DEFLATED,compresslevel=6) as z:
 for f in files:z.write(f,f.relative_to(O))
with ZipFile(zipfile) as z:
 assert z.testzip() is None
 for f in z.namelist():assert z.read(f)==(O/f).read_bytes()
 print('project verified',len(files),zipfile.stat().st_size)
for label in ['CheckLamp','CheckKey','CheckNote']:
 s=(D/'Logs'/(label+'.log')).read_text(encoding='utf8',errors='ignore');marks=[v for v in s.splitlines() if 'WATCH:' in v]
 (checks/(label+'.txt')).write_text('\n'.join(marks))
 assert len([v for v in marks if 'stopped' in v])==5 and 'Log file closed' in s and ': Error:' not in s
for f,n in [('Logs/audit.log','Torch-mesh.txt'),('Review/clearance.csv','Torch.csv'),('Key/Logs/contact_check.log','Key-mesh.txt'),('Key/Review/Contacts.csv','Key.csv'),('Note/Logs/checkcontact.log','Note-mesh.txt'),('Note/Logs/deskcheck.log','Note-desk.txt'),('Note/Review/contacts.csv','Note.csv'),('Note/Review/sources.csv','Source-frames.csv'),('Source/Captured/hands.jsonl','FAH-hands.jsonl')]:
 shutil.copy2(D/f,checks/n)
for key in ['','Key','Note']:
 d=D/key;p=np.load(d/'Build'/('sheet.npz' if key=='Note' else 'motion.npz'))['P'];u=np.array(json.loads((d/'Review/ue.json').read_text()))
 diff=np.linalg.norm(p-u*[1,-1,1],axis=-1)*10
 print(key or 'Torch',p.shape,'mm',diff.max());assert diff.max()<.001
for name,frames,ww,hh in [('Torch',720,2560,1440),('Key',600,2560,1440),('Note',900,2560,1440),('Capture-vs-UE',900,2240,772)]:
 f=O/(name+'.mp4')
 metadata=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,codec_name,duration,r_frame_rate,nb_frames','-of','json',str(f)]))
 v,a=metadata['streams'];print(name,v,a,flush=True)
 assert v['r_frame_rate']=='60/1' and int(v['nb_frames'])==frames and v['width']==ww and v['height']==hh and abs(float(a['duration'])-frames/60)<.03
 sp.run(['ffmpeg','-hide_banner','-v','error','-xerror','-threads','6','-i',str(f),'-f','null','-'],check=True)
print('PASS')
