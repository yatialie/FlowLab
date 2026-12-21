import os,sys,json,time
from pathlib import Path
L=Path(__file__).resolve().parents[2]
F=L.parent/'FlowHMR'
sys.path[:0]=[str(L/'deps'),str(L/'FAH-main'),str(F/'runtime/environments/cu121/site-packages')]
os.environ.update(TORCH_COMPILE_DISABLE='1',TORCHDYNAMO_DISABLE='1',FAH_HOME=str(L),FAH_SAM3D=str(F/'models/sam-3d-body-dinov3'),MANO_DIR=str(L/'mano'),FAH_WEIGHTS=str(L/'weights'))
import numpy as np,cv2,torch
import fah
from datetime import datetime
print(torch.cuda.get_device_name(0),torch.__version__)
v=Path(sys.argv[1]).resolve() if len(sys.argv)>1 and sys.argv[1]!='example' else L/'Source/EgoInput.mp4'
cap=cv2.VideoCapture(str(v));assert cap.isOpened(),v
fps=cap.get(5);print(v,fps,cap.get(7))
limit=int(sys.argv[2]) if len(sys.argv)>2 else 0
o=L/'Take05/Source'/('Capture-'+v.stem);o.mkdir(parents=True,exist_ok=True)
m=fah.load('fah-s',mode='video',device='cuda',fps=fps,contact=True,mesh='mano')
m.reset()
print('LOADED')
def clean(x):
 if torch.is_tensor(x):x=x.detach().cpu().numpy()
 return np.array(x).tolist()
cut=int(sys.argv[3]);cap.set(cv2.CAP_PROP_POS_FRAMES,cut)
i=0;count=[0,0];start=time.time()
with (o/'hands.jsonl').open('w') as log,torch.inference_mode():
 while not limit or i<limit:
  ok,im=cap.read()
  if not ok:break
  scale=min(1.,1440./max(im.shape[:2]))
  if scale<1.:im=cv2.resize(im,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
  tracked=m(im);record=[]
  for h in tracked:
   if not i:print('hand',h['is_right'],h['score'],im.shape)
   side=int(h['is_right']);count[side]+=1
   record.append({k:clean(h[k]) for k in ['track_id','is_right','joints3d','joints2d','bbox','score','contact_score','contact_score_video','contact_fingers','contact_flag_video'] if k in h})
   pts=np.array(h['joints2d']).round().astype('i')
   for j in range(5):
    finger=pts[[0,*range(1+4*j,5+4*j)]]
    cv2.polylines(im,[finger],False,(40,200,240) if side else (210,200,30),3,cv2.LINE_AA)
    for pt in finger[1:]:cv2.circle(im,tuple(pt),4,(250,250,250),-1,cv2.LINE_AA)
  if i==0:writer=cv2.VideoWriter(str(o/'preview.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),fps,(im.shape[1],im.shape[0]))
  writer.write(im)
  log.write(json.dumps({'frame':i+cut,'t':(i+cut)/fps,'hands':record,'width':im.shape[1],'height':im.shape[0]})+'\n');i+=1
  if i%30==0:log.flush();print('frames',i,count)
if i:writer.release()
print('DONE',o,i,count,'seconds',time.time()-start,'peak MiB',torch.cuda.max_memory_allocated()/1048576)

