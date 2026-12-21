from pathlib import Path
import sys,cv2,numpy as np
L=Path(__file__).resolve().parents[1]
base=Path(sys.argv[1])
if not base.is_absolute(): base=L/'NightShift'/'Saved'/'Proof'/base
cols=int(sys.argv[2]);w=int(sys.argv[3]);shots=[]
for n in sys.argv[4:]:
 p=base/('%05d.jpg'%int(n))
 if not p.exists():print(n,'absent');continue
 a=cv2.imread(str(p));im=cv2.resize(a,(w,round(w*a.shape[0]/a.shape[1])),interpolation=cv2.INTER_AREA)
 cv2.putText(im,str(n),(9,23),0,.6,(200,230,255),1,cv2.LINE_AA)
 shots.append(im)
if not shots:raise SystemExit(2)
while len(shots)%cols:shots.append(np.zeros_like(shots[-1]))
cv2.imwrite(str(L/'Review'/'ue.jpg'),np.vstack([np.hstack(shots[i:i+cols]) for i in range(0,len(shots),cols)]),[cv2.IMWRITE_JPEG_QUALITY,96])
print(len(shots))
