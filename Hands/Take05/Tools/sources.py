from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,cv2,sys,json
L=Path(__file__).resolve().parents[1];S=L/'Source';R=L/'Review'
links=json.loads((S/'urls.json').read_text())
def fetch(n):
 if ':' in n:
  n,wh,fps=n.split(':');url='https://videos.pexels.com/video-files/'+n+'/'+n+'-hd_'+wh+'_'+fps+'fps.mp4'
 else:url='https://www.pexels.com/download/video/'+n+'/'
 assert n in links
 file=S/(n+'.mp4')
 if not file.exists():
  p=file.with_suffix('.part')
  ret=sp.run(['curl.exe','-fLsS','--connect-timeout','12','--max-time','65','--retry','1','--max-filesize','135000000',url,'-o',str(p),'-w','%{url_effective}'],capture_output=True)
  if ret.returncode:print(n,'skip',ret.stderr[:144],flush=True);return
  v=cv2.VideoCapture(str(p));ok=v.isOpened();v.release()
  if not ok:print(n,'invalid',flush=True);return
  p.replace(file);(S/(n+'.txt')).write_text(links[n]+'\n'+ret.stdout.decode()+'\n')
 v=cv2.VideoCapture(str(file));fps=v.get(5);count=v.get(7);w=v.get(3);h=v.get(4);v.release()
 width=233 if w>=h else 139
 print(n, w,h,fps,count,file.stat().st_size,flush=True)
 c=4 if w>=h else 6
 sp.run(['ffmpeg','-loglevel','error','-y','-threads','2','-i',str(file),'-filter_threads','2','-vf',f'fps={11.97*fps/count:.8f},scale={width}:-2,tile={c}x{12//c}','-frames:v','1','-q:v','2',str(R/(n+'.jpg'))])
with ThreadPoolExecutor(max_workers=3) as th:list(th.map(fetch,sys.argv[1:]))
