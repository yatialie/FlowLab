"""Verify every frame in both panels against its ground-truth input after decode.
Slight luma drift is expected for 4:2:0 re-encoding.
"""
from pathlib import Path
import json,sys,cv2,subprocess as sp,numpy as np,csv
cv2.setNumThreads(2)
L=Path(__file__).resolve().parents[1];out=Path(sys.argv[1])
files={'3s':(3840,1280,90),'Full':(3840,1280,180),'UE-4K':(3840,2160,180),'Slow':(2496,832,450),'Process':(2560,1596,180)}
if (out/'Letter-Low.mp4').is_file():files['Low']=(1920,1080,180)
hdr={}
for f,(w,h,n) in files.items():
 p=out/('Letter-'+f+'.mp4')
 r=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,codec_name,duration,nb_frames,r_frame_rate','-of','json',str(p)]))
 s=r['streams'][0];hdr[f]=r['streams']
 assert (s['width'],s['height'],int(s['nb_frames']))==(w,h,n)
 assert s['r_frame_rate']=='30/1'
 assert abs(float(s['duration'])-n/30)<.001
 print(f,w,h,n,s['duration'],flush=True)
def snap(a):
 return cv2.resize(cv2.cvtColor(a,cv2.COLOR_BGR2GRAY),(256,144),interpolation=cv2.INTER_AREA).astype(np.float32)
def test(name,n):
 s=cv2.VideoCapture(str(out/('Letter-'+name+'.mp4')))
 ret=[];i=0
 while True:
  ok,a=s.read()
  if not ok:break
  h,w=a.shape[:2]
  if name in ['3s','Full','Slow']:
   A=snap(a[round(h*112/1280):round(h*1192/1280),:w//2-1])
   B=snap(a[round(h*112/1280):round(h*1192/1280),w//2+1:])
   ret.append(np.stack([A,B]))
  elif name=='Process':
   ret.append(np.stack([snap(a[78:798,:1280]),snap(a[876:,1280:])]))
  else:ret.append(snap(a))
  i+=1
 assert i==n,(name,i,n)
 s.release()
 print('decoded',name,n,flush=True)
 return np.asarray(ret)
pairs=test('Full',180);core=test('3s',90);game=test('UE-4K',180)
raw=cv2.VideoCapture(str(L/'Source'/'6787193.mp4'));raw.set(1,0)
left=[];full=[]
for i in range(180):
 ok,a=raw.read();assert ok and abs(raw.get(1)-1-i)<.01
 left.append(snap(a[168:1248,320:2240]));full.append(snap(a))
raw.release()
gt=[]
for i in range(180):
 a=cv2.imread(str(L/'NightShift'/'Saved'/'Proof'/'Player'/f'{i:05d}.jpg'))
 assert a.shape==(2160,3840,3)
 gt.append(snap(a))
gt=np.array(gt)
def mae(a,b):return np.mean(np.abs(a-b),(-2,-1))
res={}
def compare(k,a,b,limit=3.8):
 err=mae(a,b)
 r=np.percentile(err,[0,50,95,100]).round(4).tolist();res[k]=r
 print('MAE',k,r,flush=True);assert r[-1]<limit
 return err
ea=compare('source_pair',pairs[:,0],left)
eb=compare('game_pair',pairs[:,1],gt)
ec=compare('game_raw',game,gt)
assert np.count_nonzero(mae(game[1:],game[:-1])<.001)==0
compare('compared_selection',core,pairs[75:165])
review=test('Slow',450);compare('review_normal',review[:90],core)
compare('review_slow',review[90:],core.repeat(4,axis=0))
process=test('Process',180);compare('process_original',process[:,0],full)
compare('process_game',process[:,1],gt)
if 'Low' in files:
 low=test('Low',180);assert np.count_nonzero(mae(low[1:],low[:-1])<.001)==0
np.savetxt(out/'Checks'/'FrameCheck.csv',np.stack([np.arange(180),np.arange(180),ea,eb,ec],1),header='game_frame,source_frame,pair_source_luma_mae,pair_ue_luma_mae,clean_ue_luma_mae',fmt=['%d','%d','%.6f','%.6f','%.6f'],delimiter=',',comments='')
(out/'Checks'/'Video.json').write_text(json.dumps(dict(streams=hdr,mae=res),indent=2),encoding='utf8')
print('ALL OK',flush=True)