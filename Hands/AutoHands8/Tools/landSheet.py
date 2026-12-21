from pathlib import Path
import numpy as np,cv2,json
from stages import R
v=json.loads((R/'Bench/visible_samples.json').read_text())
n=json.loads((R/'Bench/game_audit.json').read_text())['Campaign'].split()
images=[]
for i,label in enumerate(n):
 if i%12==0:img=cv2.imread(str(R/'Review'/f'Scan{i//12}.jpg'))
 x=i%3;y=i%12//3;cell=img[y*272:(y+1)*272,x*448:(x+1)*448].copy()
 assert len(v[i] or [])//2==(int(label) if label!='X'else 0)
 if not v[i]:continue
 for xx,yy in np.array(v[i]).reshape(-1,2):
  cv2.circle(cell,(xx,yy),12,(255,254,17),2,cv2.LINE_AA)
  cv2.drawMarker(cell,(xx,yy),(255,255,0),cv2.MARKER_CROSS,11,2)
 images.append(cv2.resize(cell,(249,151),interpolation=cv2.INTER_AREA))
while len(images)%6:images.append(np.zeros_like(images[0]))
cv2.imwrite(str(R/'Review/PositionLabels.jpg'),np.vstack([np.hstack(images[i:i+6])for i in range(0,len(images),6)]),[1,96])