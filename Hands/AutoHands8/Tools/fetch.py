"""Offline benchmark inputs only. Select public pairs by central directory, verify archive CRC."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,zlib,struct,zipfile,json,hashlib,sys
HOME=Path(__file__).resolve().parents[1]
B=HOME/'Bench'
pairs={'Staple':'staple_paper/2','Zip':'zip_unzip_case/16','Domino':'arrange_topple_dominoes/4','Tiles':'assemble_disassemble_tiles/4','Desk':'declutter_desk/0','Braid':'braid_unbraid/7','Cases':'sleeve_unsleeve_cards/2','Chess':'set_up_clean_up_chessboard/2','Rake':'rake_smooth_zen_garden/1'}
url='https://ml-site.cdn-apple.com/datasets/egodex/test.zip'
total=17304529397
def download(part,start,end):
 sp.run(['curl.exe','-sfSL','--retry','3','--max-time','300','--connect-timeout','25','--max-filesize',str(end-start+1),'-r',f'{start}-{end}',url,'-o',str(part)],check=True)
 assert part.stat().st_size==end-start+1,part
if not (B/'tail.bin').exists():download(B/'tail.bin',total-1572864,total-1)
z=zipfile.ZipFile(B/'tail.bin')
def fetch(k):
 name,ft=k; file=(HOME/'Data' if ft=='mp4' else B)/(name+'.'+ft)
 item=z.getinfo('test/'+pairs[name]+'.'+ft)
 if not file.exists() or zlib.crc32(file.read_bytes())!=item.CRC:
  p=file.with_suffix('.'+ft+'.part')
  off=item.header_offset+total-(B/'tail.bin').stat().st_size
  download(p,off,off+item.compress_size+1023)
  a=p.read_bytes()
  assert a[:4]==b'PK\x03\x04'
  pos=30+sum(struct.unpack_from('<HH',a,26))
  b=a[pos:pos+item.compress_size]
  if item.compress_type==8:b=zlib.decompress(b,-15)
  assert len(b)==item.file_size and zlib.crc32(b)==item.CRC,file
  p.write_bytes(b);p.replace(file)
 print(name,item.filename,file.stat().st_size,hashlib.sha256(file.read_bytes()).hexdigest(),flush=True)
with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch,[(k,ext) for k in sys.argv[1:] for ext in ['mp4','hdf5']]))