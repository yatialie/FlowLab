from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,cv2,sys,json
from pathlib import Path
L=Path(__file__).resolve().parents[1]
def get(v):
 n,fps=v.split(':')
 d=L/'Source'/(n+'-'+fps+'.mp4')
 if d.exists() and d.stat().st_size>40000:return
 for wh in ['1280_720','1920_1080','720_1280','1080_1920']:
  uri='https://videos.pexels.com/video-files/'+n+'/'+n+'-hd_'+wh+'_'+fps+'fps.mp4'
  rc=sp.run(['curl.exe','-sfSL','--connect-timeout','16','--max-time','62','-o',str(d)+'.part',uri])
  if rc.returncode==0:
   a=cv2.VideoCapture(str(d)+'.part')
   if a.isOpened():
    info=(a.get(3),a.get(4),a.get(5),a.get(7));a.release()
    Path(str(d)+'.part').replace(d);d.with_suffix('.txt').write_text(uri)
    print(n,info,uri,flush=True)
    sp.run(['ffmpeg','-loglevel','error','-y','-i',str(d),'-vf',f'fps={11.8*info[2]/info[3]:.6f},scale=282:-2,tile=4x3','-frames:v','1','-q:v','2',str(L/'Review'/(n+'.jpg'))])
    return
  print(n,wh,fps,rc.returncode,flush=True)
with ThreadPoolExecutor(max_workers=5) as e:list(e.map(get,sys.argv[1:]))

