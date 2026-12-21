"""AutoHands desktop and CLI entry. Only video and a fixed local rig are required."""
import os,sys,time,json,tempfile,subprocess as sp,hashlib,shutil,math,datetime
from pathlib import Path
from fractions import Fraction
from stages import step,R
from record import capture,encode,verify,probe,PLAYER,available,sha,FLAGS
from articulation import start as retarget
from observe import votes
from rescue import ingest
from guard import apply as disambiguate
import numpy as np
def event(progress,msg):
 print(f'@@ {progress:.3f} {msg}',flush=True)
def rational(val):
 try:return float(Fraction(val))
 except (ValueError,ZeroDivisionError,TypeError):return 0.
def normalise(path,dest):
 # Use actual presentation timestamps so screen recorders and VFR sources cannot
 # silently desynchronize playback. Leave native CFR clips alone.
 info=probe(path)
 fps=rational(info.get('avg_frame_rate'));rate=rational(info.get('r_frame_rate'))
 raw=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','csv=p=0',str(path)],creationflags=FLAGS)
 ts=[]
 for row in raw.decode('utf8','ignore').splitlines():
  try:ts.append(float(row.split(',')[0]))
  except ValueError:pass
 ts=np.sort(np.asarray(ts,float));duration=ts[-1]-ts[0] if len(ts)>=2 else 0.
 if duration<=0:raise ValueError('找不到可用的连续视频帧')
 if not fps:fps=(len(ts)-1)/duration
 fixed=len(ts)>1 and np.max(np.abs((ts-ts[0])*fps-np.arange(len(ts))))<.21
 import cv2
 cap=cv2.VideoCapture(str(path));true_n=int(cap.get(7));decoded=cap.get(5);rw,rh=int(cap.get(3)),int(cap.get(4));cap.release()
 wide=rw/max(1,rh)
 if min(info['width'],info['height'])<72:raise ValueError('画面太小，无法辨认手部')
 if not .2<=wide<=5.5 and wide!=0:raise ValueError('该画幅过于狭长')
 allowed=path.suffix.lower() in ('.mp4','.m4v','.mov','.avi','.mkv')
 if fixed and 5<=fps<=120 and true_n==len(ts) and abs(decoded-fps)<.006 and allowed:
  return path,dict(normalized=False,frames=true_n,fps=fps,duration=true_n/fps,originalFrames=len(ts),width=rw,height=rh)
 if fps<1 or fps>240:fps=rate if 1<=rate<=120 else 30.
 target=min(120,max(5,fps));standards=[12,15,20,24000/1001,24,25,30000/1001,30,48,50,60000/1001,60,90,120]
 best=min(standards,key=lambda x:abs(x-target))
 if abs(best-target)<.6:target=best
 if not fixed and 21.<target<31.:target=30.
 out=dest/'constant.mp4'
 event(.02,f'保留源时长，转为固定帧率 {target:.3f} fps')
 sp.run(['ffmpeg','-nostdin','-y','-loglevel','error','-threads','3','-i',str(path),'-map','0:v:0','-an','-vf',f'fps={Fraction(target).limit_denominator(1001)},pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-crf','13','-threads','5','-preset','veryfast','-pix_fmt','yuv420p','-g','30',str(out)],creationflags=FLAGS,check=True)
 norm=probe(out);nf=int(norm['nb_frames']);r=rational(norm['avg_frame_rate'])
 if abs(nf/r-duration)>max(.4,3./r):raise ValueError('转码时长不一致')
 return out,dict(normalized=True,frames=nf,fps=r,duration=nf/r,originalFrames=len(ts),width=norm['width'],height=norm['height'])
def report(d,folder,name,video,inputInfo,run,has_clip):
 a=json.loads((folder/'summary.json').read_text())
 secs=a['duration'];fps=a['fps']
 events=list(zip('左右',a['observed'],a['playback']['temporalOnly'],a['playback']['opticalOnly'],a['unresolved'],a['reverseOnly']))
 q=''.join(f'| {h}手 | {i} | {j} | {z} | {k} | {r} |\n' for h,i,j,z,k,r in events)
 warn='。多种裁切的结果分歧较大，建议检查画面边缘。' if a['camera'].get('uncertain') else '。'
 limits='注意有未解决的交叠，见 review.csv。' if a['intersections'] or any(m['hitFrames'] for m in a['between']) else '在所选分区和采样时刻未检出残余交叠。'
 msg=f"""# {video.stem} · 手部识别记录

本次用时 {run/60:.1f} 分钟。{a['frames']} 帧，{fps:.4f} fps，{secs:.3f} 秒。{a['method']} 模型，水平视角 {a['camera']['fov']:.2f}°{warn}

| 轨道 | 直接检出 | 短时推算 | 光流延续 | 画外或缺失 | 只在反向检出 |
|---|---:|---:|---:|---:|---:|
{q}
直接检出表示该帧有可用画面候选，可能使用反向或暗部补检。短缺口由前后帧推算。光流只延续整体运动，两者都单独列出。发生轨迹跳变、出画或证据不足时可能暂时隐藏该手。数字只表示跟踪状态。新的指尖证据见 [finger_evidence.csv](finger_evidence.csv)。

共 {a['review']} 个复查点。{limits} 检查对象是独立手指之间、手指与掌腕、两手间的网格。不覆盖衣袖、指缝连接面、道具和皮肤的所有褶皱。表面避让引起的最大关节点位移约 {a['maxCorrectionMm']:.1f} 毫米。

{'[同步审片](Review.html) 可切换左右手放大、逐帧或慢放。' if has_clip else '这次没有录制对比视频。'} 在播放器按 E 跳至下一处，空格暂停，方向键逐帧，F 切慢放，V 换视角，H 显示信息。原始跟踪见 [tracking.csv](tracking.csv)，标记见 [review.csv](review.csv)。

这是单目、相机坐标系下的估计。手指间距来自跟踪器，不能证实真实物体接触。UE 使用固定手模，未重建道具或全身。仅供本机研究和非商业测试。
"""
 (folder/'说明.md').write_text(msg,encoding='utf8')
 exe=R/'Player/Windows/NightShift.exe'
 cmd='@echo off\r\nstart "" "'+str(exe)+'" -Take="%~dp0'+name+'.ahp" -LoopReel -Info -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages\r\n'
 (folder/'Play.cmd').write_bytes(cmd.encode('ascii'))
def process(path,quality='full',fov=None,with_blender=True,fbx=True,make_video=True,baseline=False,work=None,label='Performance'):
 start=time.time();path=Path(path).resolve()
 if not path.is_file():raise ValueError('找不到视频')
 if not label.isascii() or not label.isalnum():raise ValueError('Invalid run label')
 key=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+sha(path)[:8]
 d=Path(work).resolve() if work else R/'UserRuns'/key
 if d.exists() and any(d.iterdir()):raise FileExistsError('处理目录应为空，请选择新的工作目录。')
 d.mkdir(exist_ok=True,parents=True)
 folder=d/'Export';folder.mkdir(exist_ok=True)
 event(.01,'检查分辨率和时间戳')
 video,info=normalise(path,d)
 (d/'input.json').write_text(json.dumps(dict(source=str(path),hash=sha(path),prepared=str(video),quality=quality,**info),ensure_ascii=False,indent=2),encoding='utf8')
 print('INPUT',info,flush=True)
 if quality=='full' and not (R.parent/'weights/fah/model.pt').exists():raise FileNotFoundError('FAH-L 权重缺失，可选轻量模式')
 if baseline:step('detect',video,d,'base')
 event(.045,'从多帧估算镜头视角')
 if fov is None:
  try:step('lens',video,d)
  except sp.CalledProcessError:
   event(.06,'多帧求解失败，改用单帧多次估计')
   try:
    step('camera',video,d)
    alt=json.loads((d/'camera.json').read_text());alt['uncertain']=True
   except sp.CalledProcessError:
    event(.065,'没有可靠的镜头参数，使用 85° 并标记复查')
    alt={'fov':85.,'uncertain':True,'method':'fixed fallback'}
   (d/'optics.json').write_text(json.dumps(alt))
  fov=json.loads((d/'optics.json').read_text())['fov']
 else:
  (d/'optics.json').write_text(json.dumps(dict(fov=float(fov),method='specified',uncertain=False)))
 if not 10.<=float(fov)<=155:raise ValueError('视角必须在 10 至 155 度之间')
 if baseline:step('detect',video,d,'camera','--fov',str(fov))
 args=['--model','fah' if quality=='full' else 'fah-s','--fov',str(fov),'--edge','1920','--enhance']
 event(.09,'正向识别左右手和接触概率')
 step('detect',video,d,'ahead',*args)
 event(.34,'反向追踪遮挡和短时漏检')
 step('detect',video,d,'return',*args,'--reverse','--flip')
 event(.585,'合并双向证据，检查镜头切换')
 step('fusion',video,d);disambiguate(d);votes(d)
 event(.59,'检查光照和暗部轨迹')
 selected=ingest(video,d,quality)
 event(.604,'按手型还原指节，检查图像运动和遮挡')
 step('reconstruct',selected);step('continuity',video,selected)
 fusion=dict(np.load(selected/'Active/fusion.npz'))
 if not fusion['obs'].any():raise RuntimeError('未直接检出手部，停止导出以避免生成虚假动作')
 event(.62,'估计前臂方向，求解手指和腕部')
 solved=retarget(video,selected,folder,label,with_blender,fbx)
 if make_video:
  event(.755,'录制独立 UE 场景')
  from viewer import single
  with tempfile.TemporaryDirectory(dir=d,prefix='capture-') as temp:
   pics=capture(solved,folder/(label+'.ahp'),temp,label,'delivery',2560)
   event(.885,'按同一帧号合成对比视频')
   encode(video,pics,folder,label,'',available())
   event(.935,'完整回读，核对双画面和黑帧')
   verify(video,pics,folder,label)
   shutil.copyfile(Path(temp)/(label+'-proof.json'),folder/'runtime.json')
   shutil.copyfile(Path(temp)/label/'poses.bin',folder/'ue-pose.bin')
   shutil.copyfile(Path(temp)/(label+'-luma.csv'),folder/'video-check.csv')
   single(folder,label,path.stem)
 report(d,folder,label,path,info,time.time()-start,make_video)
 event(1.,'已完成')
 print('OUTPUT_DIR',folder,flush=True)
 return folder
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description='Offline video to UE hands')
 p.add_argument('video');p.add_argument('--quality',choices=['full','fast'],default='full');p.add_argument('--fov',type=float)
 p.add_argument('--no-blender',action='store_true');p.add_argument('--no-fbx',action='store_true');p.add_argument('--no-video',action='store_true')
 p.add_argument('--baseline',action='store_true');p.add_argument('--work');p.add_argument('--label',default='Performance')
 a=p.parse_args()
 process(a.video,a.quality,a.fov,not a.no_blender,not (a.no_fbx or a.no_blender),not a.no_video,a.baseline,a.work,a.label)