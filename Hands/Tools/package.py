from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib,sys
dest=Path(sys.argv[1])
base=Path(__file__).resolve().parents[1]
src=base/'Final/NightShift'
files=[src/'说明.md',src/'Play.cmd',src/'NightShift.uproject',*sorted((src/'Config').glob('*.ini')),*sorted((src/'Content').rglob('*.uasset')),*sorted((src/'Content').rglob('*.umap'))]
assert len(files)==44
with ZipFile(dest/'NightShift-UE59.zip','w',ZIP_DEFLATED,compresslevel=5) as z:
 for p in files:
  key=p.relative_to(src.parent)
  assert (dest/key).read_bytes()==p.read_bytes(),p
  z.write(p,key)
with ZipFile(dest/'NightShift-UE59.zip') as z:assert z.testzip()==None
print('OK',len(files),sum(p.stat().st_size for p in files))
weightlog=[]
for ln in (base/'weights/SHA256SUMS').read_text().splitlines():
 h,n=ln.split()
 if n.startswith(('fah-s/','shared/')):
  p=base/'weights'/n
  with open(p,'rb') as f:
   digest=hashlib.sha256()
   for b in iter(lambda:f.read(1024*1024),b''):digest.update(b)
  assert digest.hexdigest()==h
  weightlog.append('PASS '+n+' '+h)
print('Weights OK',len(weightlog));(base/'Review/checksums.txt').write_text('\n'.join(weightlog))
