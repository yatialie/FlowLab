"""Inspection list selected exclusively from full-frame source thumbnails.
Every timestamp refers to the uncut 30fps input. The list cannot be supplied to recognition."""
from pathlib import Path
from record import ROOT as R,sha
import numpy as np,sys,json,cv2,datetime as dt
scene=[(0,8,'取药与翻越'),(17,20,'夜视开门'),(26,29,'推开挡板'),(53,56,'奔跑与持瓶'),(91,95,'使用药瓶'),(112,119,'拉下开关'),(122,125,'钥匙与锁'),(153,156,'侧身冲刺'),(170,175,'双手用药'),(196,198,'按下按钮'),(202,204,'持物转身')]
src=R/'Data/Courtyard.mp4'
def plan():
 q=R/'Check/Courtyard-scenes.json'
 rows=[dict(a=i*30,b=j*30,title=name)for i,j,name in scene]
 if not q.exists():
  q.write_text(json.dumps(dict(locked=dt.datetime.now(dt.timezone.utc).isoformat(),input=sha(src),type='Highlights by source actions only. No 3D poses or tracking results reviewed. End is exclusive.',scenes=rows),ensure_ascii=False,indent=1),encoding='utf8')
 assert json.loads(q.read_text(encoding='utf8'))['scenes']==rows
def montage():
 cv2.setNumThreads(2)
 cap=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);blocks=[]
 for i,j,m in scene:
  for n in range(i*30+7,j*30,15):
   cap.set(1,n);ok,im=cap.read();assert ok
   v=np.zeros((202,324,3),'u1');v[:182]=cv2.resize(im,(324,182),interpolation=cv2.INTER_AREA)
   cv2.putText(v,f'{len(blocks)+1:02}     {n/30:6.2f} s    F{n:04}',(5,197),0,.45,(210,229,233),1,cv2.LINE_AA)
   blocks.append(v)
 cap.release()
 print('EVENT SAMPLE',len(blocks),'frames')
 while len(blocks)%4:blocks.append(np.zeros_like(blocks[0]))
 for page,i in enumerate(range(0,len(blocks),24)):
  cv2.imwrite(str(R/'Review'/('eventscan'+str(page)+'.jpg')),np.vstack([np.hstack(blocks[t:t+4])for t in range(i,min(i+24,len(blocks)),4)]),[cv2.IMWRITE_JPEG_QUALITY,94])
if __name__=='__main__':plan();montage()
