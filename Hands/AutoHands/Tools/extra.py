"""Additional non-benchmark close-up. Public Commons original, not the derived FAH comparison."""
from pathlib import Path
import subprocess as sp,hashlib
L=Path(__file__).resolve().parents[1];n="How_to_crochet_sl_st_turning_into_ch.webm"
# The Commons addressing layout uses a prefix of the MD5 of the filename.
x=hashlib.md5(n.encode(),usedforsecurity=False).hexdigest()
url=f'https://upload.wikimedia.org/wikipedia/commons/{x[0]}/{x[:2]}/{n}'
print('Bastique CC BY 4.0',url,flush=True)
dest=L/'Data/Crochet.webm'
if not dest.exists():
 part=L/'Data/Crochet.part'
 sp.run(['curl.exe','-fLsS','--connect-timeout','20','--max-time','260','--retry','2',url,'-o',str(part)],check=True)
 sp.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,nb_frames,r_frame_rate,avg_frame_rate,duration:format=duration',str(part)],check=True)
 part.replace(dest)
print('Source checksum',hashlib.sha256(dest.read_bytes()).hexdigest())
