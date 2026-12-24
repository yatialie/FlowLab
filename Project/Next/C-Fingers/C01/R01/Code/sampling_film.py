"""Same level, same pose, two game render settings. Shows the contact interval up close."""
import sys
import subprocess as sp
import cv2
from take import RUN, REVIEW, np

src=RUN/sys.argv[1]
a=src/"MannySurface/Frames"
b=src/"MannySampling/Frames"
x,y=[np.loadtxt(f/"runtime.csv",delimiter=",") for f in [a,b]]
assert x.shape==y.shape==(675,50) and np.array_equal(x,y)
dest=REVIEW/"Manny-Sampling.mp4"
font=r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc':fontsize=28:fontcolor=0xe4f1fa"
cmd=["ffmpeg","-hide_banner","-v","error","-n"]
for folder in [a,b]:
    cmd+=["-threads","2","-framerate","30","-start_number","610","-i",str(folder/"%06d.jpg")]
chain="".join(f"[{i}:v]trim=end_frame=49,crop=660:478:784:252,scale=960:696:flags=lanczos,setsar=1[z{i}];" for i in (0,1))
chain+=("[z0][z1]hstack=shortest=1,pad=1920:766:0:70:color=0x0e1a25,"
         f"{font}:x=28:y=18:text='Manny    /    TAA   默认回放',"
         f"{font}:x=990:y=18:text='Manny    /    FXAA   同一动画',"
         f"{font}:x=1540:y=18:text='0.25×    F %{{eif\\:n+610\\:d}}',"
         "settb=1/30,setpts=4*N,tpad=stop_mode=clone:stop_duration=0.2,fps=30:round=up,format=yuv420p[v]")
cmd+=["-filter_complex_threads","4","-filter_complex",chain,"-map","[v]","-frames:v","196","-c:v","libx264","-threads","4","-preset","veryfast","-crf","14","-movflags","+faststart",str(dest)]
sp.run(cmd,check=True,creationflags=sp.CREATE_NO_WINDOW)
video=cv2.VideoCapture(str(dest))
for i in range(196):
    ok,frame=video.read()
    assert ok and frame.shape[:2]==(766,1920)
    if i==129:
        cv2.imwrite(str(REVIEW/"Manny-F642.jpg"),frame,[cv2.IMWRITE_JPEG_QUALITY,95])
assert not video.read()[0]
print("Both render passes with identical runtime samples verified.")
