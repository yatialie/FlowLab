"""RGB-only, deterministic occlusion fixture. No moment picked from detector or reference.
Build a cut sequence from four untouched tasks with fixed rectangles that block an
unknown subset of landmarks. The benchmark later tests only reference points covered.
"""
import cv2,sys,subprocess as sp,numpy as np,json,shutil,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];D=R/'Data';B=R/'Bench'
def main():
 rows=[];labels=[]
 # 24 s per task. Timing and geometry chosen without inspecting any new labels.
 cases=['Blocks','Dishes','Chopsticks','Cloth'];length=720
 w=1920;h=1080;fps=30;cv2.setNumThreads(2)
 out=D/'Blindfold.mp4'
 graph=['ffmpeg','-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','30','-i','-','-filter_threads','2','-c:v','libx264','-threads','4','-pix_fmt','yuv420p','-crf','12','-g','30','-preset','veryfast',str(out)]
 proc=sp.Popen(graph,stdin=sp.PIPE)
 try:
  for k,key in enumerate(cases):
   file=B/'unseen'/(key+'.mp4')
   v=cv2.VideoCapture(str(file));assert v.isOpened() and v.get(7)>=length
   n=int(v.get(7));start=(n-length)//2;v.set(1,start)
   for i in range(length):
    ok,img=v.read();assert ok
    g=i//36;delta=i%36
    level=(g+2*k)%5
    dur=[3,6,9,12,15][level];side=(g//2+k)%2
    x0=y0=x1=y1=0;style=(g//5+k)%4+1
    if 9<=delta<9+dur:
     if style==1:x0,y0,x1,y1=0,0,1050,h
     elif style==2:x0,y0,x1,y1=290,300,815,h
     elif style==3:x0,y0,x1,y1=0,440,w,690
     else:x0,y0,x1,y1=650,120,1150,1000
     if side:x0,x1=w-x1,w-x0
     img[y0:y1,x0:x1]=(29,38,44)
    rows.append([k,start+i,style,x0,y0,x1,y1,dur,delta-9])
    proc.stdin.write(img.tobytes())
   v.release()
   labels.append(dict(seq=key,start=start,count=length,first=k*length))
   print(key,start,length,flush=True)
 finally:proc.stdin.close()
 if proc.wait()!=0:raise RuntimeError('ffmpeg error')
 np.savez(B/'occlusion.npz',rows=np.array(rows),cases=cases)
 (B/'occlusion.json').write_text(json.dumps(dict(parts=labels,cycle=36,durations=[3,6,9,12,15],description='occluding panel insertions, integer pixel coordinates, four middle windows, no source joint positions used',sha=hashlib.sha256(out.read_bytes()).hexdigest()),indent=2))
 print('control ready',len(rows),flush=True)
if __name__=='__main__':main()