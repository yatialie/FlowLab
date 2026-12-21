import numpy as np,cv2,json
from stages import R
from fusion import intervals
from identity8 import conflict
path=R/'Full/Campaign/Screened';z=np.load(path/'fusion.npz')
qa=json.loads((path/'delivery-between.json').read_text())['intersections']
b=np.zeros(len(z['valid']),bool);counts=np.zeros(len(b),int)
for i,t,k,c in qa:
 if k>=56:b[i]=True;counts[i]+=c
regions=intervals(b,z['cuts'])
major=[]
for a,b in regions:
 i=a+np.argmax(counts[a:b]);major.append([counts[i],i])
r=json.load(open(R/'Trials/Rate/Campaign/motion_audit.json'))['current']['maxFrames']
ids=sorted(set([i for _,i in sorted(major,reverse=True)[:12]]+[i for i,s,a,w,t in r if a>58 or w>47]))
print('events',len(regions),'selected',len(ids),flush=True)
a=dict(z);x=a['valid'];u=a['uv'];z=np.load(R/'Full/Campaign/observations.npz')['valid']
images=[];cap=cv2.VideoCapture(str(R/'Data/Campaign.mp4'))
for i in ids:
 cap.set(1,int(i));ok,img=cap.read();assert ok
 shot=cv2.resize(img,(426,240),interpolation=cv2.INTER_AREA)
 tag=f'{i} / {int(counts[i])} / '
 for h in range(2):
  if not x[i,h]:tag+=' - ';continue
  tag+=' '+('X'if a['obs'][i,h]else 'I')+('+'if z[i,h]else '-')
  p=np.int32(u[i,h]/a['size']*[426,240])
  c=(11,223,244)if h==0 else (244,110,174)
  for j in range(1,21):cv2.line(shot,p[j],p[0 if j%4==1 else j-1],c,2,cv2.LINE_AA)
 if x[i].all():tag+=f'   {conflict(*u[i],a["size"])[1]:.2f}'
 shot[:24]=(21,13,32);cv2.putText(shot,tag,(7,18),0,.52,(252,220,194),1,cv2.LINE_AA);images.append(shot)
cap.release()
while len(images)%4:images.append(np.zeros_like(images[0]))
cv2.imwrite(str(R/'Review/alerts8.jpg'),np.vstack([np.column_stack(images[k:k+4])for k in range(0,len(images),4)]))
