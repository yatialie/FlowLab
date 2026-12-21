"""Separate first-person game entry. Independent of the stable desktop preset and all test recordings.
Pass an ordinary video. Run from the installed AutoHands environment. All model operations are local."""
import argparse,datetime,json,os,shutil,sys,time
from pathlib import Path
from record import ROOT as R,sha
from pipeline import normalise,event,report
from engine8 import read_video,evidence,recover
from final8 import resolve_coverage
from egofield82 import prepare,fit,publish
def recognize(video,root,quality='full',fov=None):
 event(.04,'从画面估算相机视角')
 read_video(video,root,quality,fov,False,event)
 evidence(video,root,quality,True,event)
 event(.67,'校准手型，检查持续遮挡')
 w=recover(root,'game')
 resolve_coverage(video,root,w)
 event(.68,'核查玩家近景与背景，寻找快速出现的手部轨迹')
 return prepare(root,'Near')
def process(source,quality='full',fov=None,make_video=True):
 start=time.time();path=Path(source).expanduser().resolve()
 if not path.is_file():raise FileNotFoundError(path)
 name='Performance'
 tag='Near-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-'+sha(path)[:8]
 root=R/'UserRuns'/tag
 root.mkdir(parents=True,exist_ok=False)
 dest=root/'Export';dest.mkdir()
 print('RUN',root,flush=True)
 video,info=normalise(path,root)
 meta=dict(source=str(path),hash=sha(path),prepared=str(video),quality=quality,profile='game',build='8.2 near preview',**info)
 (root/'input.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
 solved=recognize(video,root,quality,fov)
 event(.69,'重定向到手模，检查指节和交叠')
 fit(video,solved)
 event(.72,'导出 Blender、FBX 和 UE 动作流')
 publish(solved,dest,name)
 if make_video:
  from live8 import perform,certify
  from viewer import single
  event(.76,'逐帧采集 UE 独立程序')
  view=perform(video,solved,dest,root/'Viewport',dest,name,check=False)
  event(.93,'校验视频帧与关节数据')
  certify(video,solved,dest,view,dest,name)
  shutil.copy2(view/(name+'-proof.json'),dest/'runtime.json')
  shutil.copy2(view/(name+'-luma.csv'),dest/'video-check.csv')
  single(dest,name,path.stem)
  page=dest/'Review.html'
  page.write_text(page.read_text(encoding='utf8').replace('>8.1</span>','>8.2 预览</span>').replace('AutoHands 8.1 ·','AutoHands 8.2 预览 ·'),encoding='utf8')
 report(root,dest,name,path,info,time.time()-start,make_video)
 event(1.,'本机处理完成')
 print('OUTPUT_DIR',dest,flush=True)
 return dest
def select():
 import tkinter as tk
 from tkinter.filedialog import askopenfilename
 w=tk.Tk();w.withdraw()
 file=askopenfilename(parent=w,title='AutoHands 8.2 近景预览 · 选择普通第一人称游戏录像',filetypes=[('视频','*.mp4 *.mkv *.mov *.m4v *.avi *.webm'),('全部文件','*.*')])
 w.destroy()
 return file
if __name__=='__main__':
 p=argparse.ArgumentParser(description='Single-camera automatic foreground hand capture for ordinary first-person games.')
 p.add_argument('video',nargs='?');p.add_argument('--profile',choices=['game'],default='game');p.add_argument('--fov',type=float)
 p.add_argument('--quality',choices=['full','fast'],default='full');p.add_argument('--no-video',action='store_true')
 a=p.parse_args();src=a.video or select()
 if src:
  res=process(src,a.quality,a.fov,not a.no_video)
  if not a.video:os.startfile(str(res))
