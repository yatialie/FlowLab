"""Load both shipped takes by their menu name in the Windows player and verify the visible output."""
from games import *
from scipy.spatial.transform import Rotation
import numpy as np,json,time,shutil
def probe_scene(key,index):
 home=R/'Check'/('Launch-'+str(time.time_ns()));home.mkdir()
 app=OUT/'Windows/NightShift.exe';log=home/(key+'.log')
 args=[str(app),'-game','-RenderOffscreen','-ReviewFrames',f'-Take={key}',f'-ReviewStart={index}',f'-ReviewEnd={index+1}',f'-ReviewRoot={home}',f'-ReviewGroup={key}','-NoSplash','-NoScreenMessages','-NoTextureStreaming','-NoLiveCoding','-ForceRes','-windowed','-ResX=1920','-ResY=1080','-unattended','-nosound','-NoErrorReport','-BENCHMARK','-FPS=60',f'-abslog={log}']
 sp.run(args,cwd=app.parent,check=True,creationflags=FLAGS,timeout=115)
 log_lines=log.read_text(encoding='utf8',errors='replace').splitlines()
 message=next(x for x in log_lines if 'HANDS: loaded' in x)
 assert '/Content/Takes/'+key+'.ahp' in message.replace('\\','/'),message
 dt=np.dtype([('frame','<i4'),('pose','<f4',(66,7))])
 point=np.fromfile(home/key/'poses.bin',dtype=dt)
 full=np.fromfile(OUT/'Cases'/key/'UE-pose.bin',dtype=dt)
 assert len(point)==1 and point['frame'][0]==full['frame'][index]==index
 a=point['pose'][0].astype(float);b=full['pose'][index].astype(float)
 mm=np.linalg.norm(a[:,:3]-b[:,:3],axis=-1).max()*10
 deg=np.rad2deg((Rotation.from_quat(a[:,3:]).inv()*Rotation.from_quat(b[:,3:])).magnitude()).max()
 im=cv2.imread(str(home/key/('%06d.jpg'%index)))
 ref=cv2.imread(str(R/'Revision/Viewport'/key/('%06d.jpg'%index)))
 assert im.shape==(1080,1920,3) and ref.shape==(1440,2560,3)
 tiny=lambda u:cv2.resize(u,(192,108),interpolation=cv2.INTER_AREA).astype('f')
 mean=float(np.abs(tiny(im)-tiny(ref)).mean())
 assert mm<.01 and deg<.01 and mean<6.0 and im.max()>55
 shutil.copy2(home/key/('%06d.jpg'%index),QA/(key+'-Windows.jpg'))
 return dict(frame=index,source=message,launchResolution=[1920,1080],peakDifferenceMm=mm,peakDifferenceDegrees=deg,meanColourError=mean)
if __name__=='__main__':
 cv2.setNumThreads(2)
 results={k:probe_scene(k,i)for k,i in [('Arcade',2550),('Lab',4650)]}
 (QA/'WindowsStartup.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
 print('INSTALLED PROGRAM VERIFIED',results,flush=True)