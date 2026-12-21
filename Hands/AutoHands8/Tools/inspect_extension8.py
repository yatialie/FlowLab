import numpy as np
from stages import R
from pathlib import Path
import cv2,json
def show(media,root,selection=None):
 root=R/root;src=R/media
 d=dict(np.load(root/'Calibrated/fusion.npz'))
 r=json.loads((root/'extended-info.json').read_text())
 ev=json.loads((root/'replacement.json').read_text())
 rows=[]
 cap=cv2.VideoCapture(str(src))
 for h,lo,hi,*other in r['evidence']:
  if selection is not None and not any(lo<=k<hi for k in selection):continue
  fr=[max(lo-6,0),lo-1,(lo+hi)//2,hi,min(hi+5,len(d['valid'])-1)]
  a=d['uv'][[lo-1,hi],h]/d['size']
  print(root.name,h,lo,hi,np.median(a,1).round(3).tolist(),np.round(a[:,0],3).tolist(),d['score'][[lo-1,hi],h],next((q for q in ev if q[:3]==[h,lo,hi]),[]))
  items=[]
  for i in fr:
   cap.set(1,i);ok,img=cap.read();assert ok
   img=cv2.resize(img,(328,184),interpolation=cv2.INTER_AREA)
   cv2.putText(img,str(i),(9,23),0,.6,(113,241,255),2)
   if d['valid'][i,h]:
    for p in np.int32(d['uv'][i,h]/d['size']*[328,184]):cv2.circle(img,p,2,(17,209,255),1,cv2.LINE_AA)
   items.append(img)
  rows.append(np.column_stack(items))
 cap.release()
 return rows
rows=show('Data/Campaign.mp4','Full/Campaign')+show('Data/Arcade.mp4','Full/Arcade')+show('General/Specificity.mp4','General/Inference')+show('Obstruction/Controlled.mp4','Obstruction/Work',[4850,8050])
cv2.imwrite(str(R/'Review/Gaps8.jpg'),np.vstack(rows))
