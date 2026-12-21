"""Offline paired-frame viewer. All data is embedded, media is relative to the page."""
from pathlib import Path
import numpy as np,sys,csv,json,os
from scipy.ndimage import gaussian_filter1d
from record import probe
R=Path(__file__).resolve().parents[1]
def relative(p,base):
 return Path(os.path.relpath(p,base)).as_posix()
def case(name,title,folder,movies,home,phase='本地识别',bench=''):
 folder,movies,home=map(Path,(folder,movies,home))
 d=dict(np.load(folder/'Hands.npz'));sm=json.loads((folder/'summary.json').read_text())
 marks=[]
 labels=dict(views_disagree='正反向分歧',interpolated='短时插值',loss_boundary='跟踪中断或离开画面',cut='镜头切换',fast_rotation='手腕快速旋转',mesh_offset='双手避让',finger_offset='手指避让',remaining_overlap='残余交叠',between_frames='帧间交叠',screen_delta='指尖投影偏移')
 with (folder/'review.csv').open(encoding='utf-8-sig') as f:
  for r in csv.DictReader(f):
   marks.append([int(r['frame']),' / '.join(labels[k] for k in r['reason'].split('|'))])
 n=len(d['uv']);fps=float(d['fps']);uv=d['uv']/d['size'];valid=d['valid']
 xyz=np.where(d['obs'],d['source'],np.where(valid,4,0));gap=np.round(np.nan_to_num(d['pinch_mm'],nan=-1))
 wrist=uv[:,:,0]
 edge=((wrist<0)|(wrist>1)).any(-1)&valid
 low=(d['score']<.50)&d['obs']
 xyz=xyz+np.where(edge,5,0)+np.where(low,10,0)
 portion=float(np.mean(edge[d['obs']])) if d['obs'].any() else 0.
 tip_residual=float(sm['fingerToImageHeadPx']['median'] or 0.)
 warning=[]
 if portion>=.38:warning.append(f'已检出手帧中，{portion*100:.1f}% 的手腕估计在画外。抓握方向和指尖深度不可靠。')
 if tip_residual>.022*sm['width']:warning.append(f'手模与图像跟踪的指尖偏差中位数为 {tip_residual:.0f} 像素，请对照原片。')
 if sm.get('camera',{}).get('uncertain'):warning.append('画面视角估计不稳定。')
 cropped=np.zeros((n,2,3))
 for k in range(2):
  ok=np.flatnonzero(valid[:,k])
  if not len(ok):
   cropped[:,k]=[.28+.44*k,.6,.55]
   continue
  lo=uv[ok,k].min(1);hi=uv[ok,k].max(1)
  center=(lo+hi)*.5
  target=np.maximum((hi-lo)[:,0],(hi-lo)[:,1])
  src=np.c_[center,np.clip(target*1.52,.34,.89)]
  for j in range(3):cropped[:,k,j]=np.interp(np.arange(n),ok,src[:,j])
  cropped[:,k]=gaussian_filter1d(cropped[:,k],max(.5,fps*.052),axis=0)
 trace=np.dstack([xyz,gap,np.rint(1000*cropped.clip(0,1))]).astype(int).reshape(-1,5).tolist()
 main=movies/(name+'-Compare.mp4');single=movies/(name+'-UE.mp4')
 cm=probe(main);cl=probe(single)
 top=cm['height']-round((cm['width']*.5*cl['height']/cl['width'])/2)*2
 assert int(cm['nb_frames'])==int(cl['nb_frames'])==n
 txt=f"共 {n:,} 帧。左手直接检出 {sm['observed'][0]:,} 帧，插值 {sm['shortFill'][0]} 帧，缺失或画外 {sm['unresolved'][0]} 帧。右手直接检出 {sm['observed'][1]:,} 帧，插值 {sm['shortFill'][1]} 帧，缺失或画外 {sm['unresolved'][1]} 帧。"
 if sm.get('camera',{}).get('uncertain'):txt+='不同画面估出的视角差异较大，请核对镜头视角。'
 return dict(title=title,phase=phase,notice=' '.join(warning),bench=bench,text=txt,n=n,fps=fps,band=int(top),trace=trace,marks=marks,file=relative(main,home),clean=relative(single,home),csv=relative(folder/'review.csv',home))
def write(path,entries):
 template=(R/'Tools/review.html').read_text(encoding='utf8')
 data=json.dumps(entries,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
 path.write_text(template.replace('__CASES__',data),encoding='utf8')
 print('INDEX',path,len(entries),path.stat().st_size,'bytes',flush=True)
def single(folder,title,display):
 folder=Path(folder)
 write(folder/'Review.html',[case(title,display,folder,folder,folder)])
if __name__=='__main__':single(*sys.argv[1:])