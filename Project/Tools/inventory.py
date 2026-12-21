"""Local-only inventory. Does not open links or interpret application configuration as code."""
from pathlib import Path
import os,sys,json,csv,datetime as dt,hashlib,collections,time
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parents[1]
F=P.parent
D=P/'Inventory'
D.mkdir(exist_ok=True)
def now():return dt.datetime.now().astimezone().isoformat(timespec='seconds')
def save(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def read(file):return file.read_text(encoding='utf-8-sig').strip()
W=Path(read(P/'History/OriginalWorkspace.txt'))
areas={'outputs':'Deliveries','work':'Archive/work','tmp':'Archive/tmp'}
def digest(file):
 h=hashlib.sha256()
 with open(file,'rb') as f:
  while True:
   part=f.read(4*1024**2)
   if not part:break
   h.update(part)
 return h.hexdigest()
def files(base,skip=()):
 todo=[Path(base)]
 while todo:
  q=todo.pop()
  with os.scandir(q)as it:
   for e in it:
    if Path(e.path) in skip or e.name=='.git':continue
    st=e.stat(follow_symlinks=False)
    if st.st_file_attributes & 1024:continue
    if e.is_dir(follow_symlinks=False):todo.append(e.path)
    elif e.is_file(follow_symlinks=False):yield Path(e.path),st.st_size
def csv_write(path,header,records):
 with path.open('w',encoding='utf-8-sig',newline='')as handle:
  w=csv.writer(handle);w.writerow(header);w.writerows(records)
def manifest(original):
 dest=D/('before-move.tsv' if original else 'after-move.tsv')
 if original and dest.exists():raise RuntimeError('A previous baseline already exists')
 paths={}
 for old,new in areas.items():
  q=(W/old) if original else (F/new)
  assert q.exists() and q.is_dir() and not(q.stat(follow_symlinks=False).st_file_attributes&1024), q
  for file,size in files(q):
   name=new+'/'+file.relative_to(q).as_posix()
   paths[name]=(file,size)
 def get(key):
  file,size=paths[key]
  st=file.stat()
  return f'{key}\t{st.st_ino}\t{size}\t{digest(file)}\n'
 slots=sorted(paths)
 start=time.monotonic()
 with ThreadPoolExecutor(max_workers=3)as pool:
  rows=list(pool.map(get,slots))
 text='relative_path\tfile_id\tbytes\tsha256\n'+''.join(rows)
 dest.write_text(text,encoding='utf-8-sig')
 total=sum(s for _,s in paths.values())
 report=dict(time=now(),files=len(rows),bytes=total,sha256=digest(dest),seconds=round(time.monotonic()-start,1))
 if not original:
  before=D/'before-move.tsv'
  report['exactMatch']=digest(dest)==digest(before)
  if not report['exactMatch']:
   a=set(before.read_text(encoding='utf-8-sig').splitlines());b=set(text.splitlines())
   raise AssertionError([x.split('\t')[0] for x in a^b][:15])
  report['legacyPaths']={k:os.path.samefile(W/k,F/v)for k,v in areas.items()}
  assert all(report['legacyPaths'].values())
  save(D/'migration.json',report)
 print('BASELINE'if original else 'VALIDATED',report,flush=True)
def group(parts):
 root=parts[0]
 if root=='Hands':
  if len(parts)<2:return '手部动捕'
  b=parts[1]
  if b.startswith('Dev_'):return '10 独立研发工作区'
  if b=='AutoHands8':return '01 手部识别 AutoHands 8'
  if b=='LensLab':return '02 换弹基准 LensLab'
  if b in ('deps','FAH-main','mano','weights'):return '06 手部依赖与权重'
  if b in ('AutoHands','AutoHandsNext'):return '07 历史识别版本'
  return '08 早期手部动作'
 if root=='Deliveries':return '03 交付成果'
 if root=='Archive':return '09 安装与早期工作记录'
 if root=='Dance':return '05 舞蹈 Afterglow'
 if root=='FlowHMR':return '06 全身动捕程序与依赖'
 if root in ('Official','UE','Results','Rig','Logs','Takes','Tools','Video','BlenderUser'):return '04 全身动捕'
 return '00 根目录与项目资料'
def part(parts):
 level=1 if parts[0] in ('Project','Archive','FlowHMR','Deliveries','Hands','Official','Dance')else 0
 if parts[0]=='Hands'and len(parts)>1 and parts[1]in ('LensLab','AutoHands','AutoHands8','AutoHandsNext'):level=2
 return '/'.join(parts[:min(level+1,len(parts)-1)]) or '.'
def inventory():
 stats=collections.defaultdict(lambda:[0,0]);counts=collections.defaultdict(lambda:[0,0])
 rows=[]
 for f,size in files(F,skip=(D,)):
  rel=f.relative_to(F);name=rel.as_posix();parts=rel.parts
  module=group(parts);bucket=part(parts)
  for item in (stats[module],counts[bucket]):item[0]+=1;item[1]+=size
  rows.append((module,bucket,name,size,f.suffix.lower()or '-'))
 rows.sort()
 csv_write(D/'files.csv',['分类','目录','项目相对路径','字节','扩展名'],rows)
 csv_write(D/'folders.csv',['目录','文件数','字节','GiB'],[(k,c,s,round(s/(1024**3),4))for k,(c,s)in sorted(counts.items())])
 csv_write(D/'groups.csv',['用途','文件数','字节','GiB'],[(k,c,s,round(s/(1024**3),4))for k,(c,s)in sorted(stats.items())])
 info=dict(when=now(),project=str(F),files=len(rows),bytes=sum(r[3]for r in rows),scope='All physical files under the project root except Project/Inventory, Git internals and reparse points. Sizes are logical bytes.',groups=dict(sorted(stats.items())))
 save(D/'index.json',info);print(info)
if __name__=='__main__':
 if sys.argv[1:]==['--baseline']:manifest(True)
 elif sys.argv[1:]==['--verify-move']:manifest(False)
 elif not sys.argv[1:]:inventory()
 else:raise SystemExit('Use without parameters to refresh the current inventory.')
