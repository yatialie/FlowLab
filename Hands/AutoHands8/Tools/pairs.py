"""Read only complete selected items from the official RGB/kinematics archives. Verify CRCs."""
import concurrent.futures as cf,struct,zipfile,zlib,sys,time,requests,random,re,os,json
from pathlib import Path
L=Path(__file__).resolve().parents[1];B=L/'Bench'
class Archive:
 def __init__(self,k):
  self.k=k;self.file=B/('tail.bin' if k=='test' else k+'.tail')
  self.n=17304529397 if k=='test' else int(re.findall(r'Content-Length: (\d+)',(B/(k+'.headers')).read_text(),re.I)[-1])
  self.z=zipfile.ZipFile(self.file);self.url='https://ml-site.cdn-apple.com/datasets/egodex/'+k+'.zip'
 def get(self,path,dst,idx):
  dst.mkdir(exist_ok=True,parents=True)
  url=self.url
  entries=[self.z.getinfo(self.k+'/'+path+'.'+s)for s in ['hdf5','mp4']]
  start=min(a.header_offset for a in entries)
  end=max(a.header_offset+a.compress_size+256 for a in entries)-1
  files=[dst/(idx+'.'+s) for s in ('hdf5','mp4')]
  if all(p.exists() and zlib.crc32(p.read_bytes())==e.CRC for p,e in zip(files,entries)):return True
  if end-start>sum(a.compress_size for a in entries)+16384:raise RuntimeError('not neighbours '+str(path))
  off=self.n-self.file.stat().st_size
  for j in range(6):
   try:
    with requests.get(url,headers={'Range':f'bytes={start+off}-{end+off}'},stream=True,timeout=(24,60)) as resp:
     if resp.status_code!=206:raise IOError('status '+str(resp.status_code))
     buf=resp.content
     for item,file in zip(entries,files):
      z=item.header_offset-start
      assert buf[z:z+4]==b'PK\x03\x04'
      pos=z+30+sum(struct.unpack_from('<HH',buf,z+26))
      raw=buf[pos:pos+item.compress_size]
      if item.compress_type==8:raw=zlib.decompress(raw,-15)
      assert len(raw)==item.file_size and zlib.crc32(raw)==item.CRC
      q=file.with_suffix('.stage');q.write_bytes(raw);q.replace(file)
     (dst/(idx+'.txt')).write_text(self.k+'/'+path)
     print('OK',idx,path,len(buf),flush=True);return True
   except Exception as e:
    print('Retry',idx,str(e)[:85],flush=True);time.sleep(j+1.)
  return False
def select(archive):
 ban={'arrange_topple_dominoes','braid_unbraid','declutter_desk','assemble_disassemble_tiles','staple_paper','sleeve_unsleeve_cards','zip_unzip_case','set_up_clean_up_chessboard','fold_stack_unstack_unfold_cloths','wash_put_away_dishes','use_chopsticks','rake_smooth_zen_garden'}
 groups={};rng=random.Random(11790)
 for a in archive.z.infolist():
  if not a.filename.endswith('.mp4') or len(a.filename.split('/'))!=3:continue
  _,task,n=a.filename.split('/')
  annot=archive.z.getinfo(a.filename[:-3]+'hdf5').file_size
  if task in ban or not (680000<=annot<=1700000) or a.file_size>9000000:continue
  groups.setdefault(task,[]).append(task+'/'+n[:-4])
 rows=[]
 for i in range(6):
  for k in sorted(groups):
   if groups[k]:rows.append(groups[k].pop(rng.randrange(len(groups[k]))))
 return rows
if __name__=='__main__':
 k=sys.argv[1];a=Archive(k)
 if k=='test':
  rows=[('Blocks','assemble_disassemble_soft_legos/4'),('Chopsticks','use_chopsticks/5'),('Board','set_up_clean_up_chessboard/2'),('Dishes','wash_put_away_dishes/1'),('Cloth','fold_stack_unstack_unfold_cloths/2')]
  folder=B/'unseen'
 else:
  cases=select(a);base='P' if k=='part1' else 'E'
  rows=[(base+('%03d'%i),v)for i,v in enumerate(cases[:int(sys.argv[2])])]
  folder=L/'Train'/'input'
 (B/(k+'_selected.json')).write_text(json.dumps(dict(rows),indent=1))
 print(k,len(rows),'selected')
 def work(row):return a.get(row[1],folder,row[0])
 with cf.ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 4) as pool:res=list(pool.map(work,rows))
 print('TOTAL',sum(res),len(res))