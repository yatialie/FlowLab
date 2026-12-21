"""Sample paired frames without changing the scored media."""
from pathlib import Path
import sys,cv2,numpy as np,json,os
L=Path(__file__).resolve().parents[1]
def check(name,ids,output='row'):
 d=L/'Runs'/name
 r=cv2.VideoCapture(str(L/'Data'/(name+'.mp4')))
 meta=json.loads((d/'Export/summary.json').read_text());n=meta['frames']
 pics=[]
 if not ids:ids=[0,n//5,n*2//5,n*3//5,n*4//5,n-1]
 for i in ids:
  r.set(1,int(i));ok,img=r.read();assert ok
  folder=L/'Check/Final'/name
  if not folder.exists():folder=L/'Check'/name
  ue=cv2.imread(str(folder/('%06d.jpg'%i)))
  assert ue is not None
  row=np.hstack([cv2.resize(src,(512,288),interpolation=cv2.INTER_AREA)for src in (img,ue)])
  cv2.putText(row,f'{name}  F{i}   {i/30:.2f}s',(8,23),0,.49,(0,0,0),4,cv2.LINE_AA)
  cv2.putText(row,f'{name}  F{i}   {i/30:.2f}s',(8,23),0,.49,(245,245,245),1,cv2.LINE_AA)
  pics.append(row)
 r.release();return np.vstack(pics)
if __name__=='__main__':
 cols=[]
 for group in sys.argv[1:]:
  name,*ids=group.split(':');cols.append(check(name,list(map(int,ids))))
 cv2.imwrite(str(L/'Review'/'row.jpg'),np.vstack(cols),[1,94])