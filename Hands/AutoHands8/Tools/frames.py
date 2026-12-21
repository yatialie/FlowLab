from pathlib import Path
import numpy as np,cv2,sys
L=Path(__file__).resolve().parents[1]
def show(folder,ids=(),wid=465,cols=3,name='sheet'):
 path=Path(folder)
 if not path.is_dir():path=L/'NightShift/Saved/Proof'/folder
 files=sorted(path.glob('*.jpg'))
 if not ids:ids=[int(k.stem) for k in files[:18]]
 ims=[]
 for i in ids:
  p=path/('%06d.jpg'%i)
  if not p.exists():p=path/('%05d.jpg'%i)
  a=cv2.imdecode(np.fromfile(p,np.uint8),1)
  b=cv2.resize(a,(wid,round(wid*a.shape[0]/a.shape[1])),interpolation=cv2.INTER_AREA)
  cv2.putText(b,str(i),(9,21),cv2.FONT_HERSHEY_SIMPLEX,.52,(40,40,40),3,cv2.LINE_AA)
  cv2.putText(b,str(i),(9,21),cv2.FONT_HERSHEY_SIMPLEX,.52,(239,234,226),1,cv2.LINE_AA)
  ims.append(b)
 while len(ims)%cols:ims.append(np.zeros_like(ims[0]))
 cv2.imwrite(str(L/'Review'/(name+'.jpg')),np.vstack([np.hstack(ims[i:i+cols]) for i in range(0,len(ims),cols)]),[1,94])
if __name__=='__main__':show(sys.argv[1],[int(k) for k in sys.argv[4:]],int(sys.argv[3]),int(sys.argv[2]))