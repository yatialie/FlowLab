"""Use the full, normalized RGB frame on the left and the unmodified 1920x1080 game view on the right."""
import os, json, math, subprocess as sp
import cv2, numpy as np
from pipeline import event, digest, NO_WINDOW, save

def compare(out,spec,source,offset,original):
    event(91,'合成原片、原声与 UE 实际游戏画面')
    cv2.setNumThreads(2)
    info=cv2.VideoCapture(str(source))
    w,h=info.get(3),info.get(4)
    info.release()
    if min(w,h)<1:raise RuntimeError('原片不可读取')
    left=min(1920,max(640,2*math.ceil(540*w/h)))
    width=left+1920
    fps=spec['fps'];n=spec['frames']
    dest=out/'Compare.mp4'
    portrait=w<h
    font=r"drawtext=fontfile='C\:/Windows/Fonts/msyhbd.ttc':fontsize=29:fontcolor=0xe9f3f8"
    graph=(f"[0:v]fps={fps},trim=start_frame={offset}:end_frame={offset+n},setpts=PTS-STARTPTS,"
           f"scale={left}:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,"
           f"pad={left}:1080:(ow-iw)/2:(oh-ih)/2:color=0x111921,setsar=1[a];"
           "[1:v]setpts=PTS-STARTPTS,setsar=1[b];"
           f"[a][b]hstack=shortest=1,pad={width}:1160:0:80:color=0x111921,"
           f"drawbox=x=0:y=76:w={left}:h=4:color=0x729ed0:t=fill,drawbox=x={left}:y=76:w=1920:h=4:color=0x57c2aa:t=fill,"
           f"{font}:x=32:y=22:text='原始视频',"
           f"{font}:x={left+38}:y=22:text='UE 5.9   /   Manny      ·      Blender  重定向',"
           f"{font}:x={width-315}:y=22:text='F %{{n}}   /   {n-1}',format=yuv420p[v]")
    opts=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-threads','3','-i',str(source),
          '-framerate',str(fps),'-threads','2','-i',str(out/'Frames/%06d.jpg'),
          '-ss',str(offset/fps),'-i',str(original),'-filter_complex_threads','3',
          '-filter_complex',graph,'-map','[v]','-map','2:a:0?','-c:a','aac','-b:a','160k',
          '-t',str(n/fps),'-c:v','libx264','-threads','5','-crf','16','-preset','veryfast',
          '-g','30','-movflags','+faststart','-y',str(out/'Compare.new.mp4')]
    sp.run(opts,creationflags=NO_WINDOW,check=True)
    event(97,'逐帧核对 UE 视频和关节')
    cap=cv2.VideoCapture(str(out/'Compare.new.mp4'))
    means=[];delta=[];diff=[];prev=None
    while True:
        ok,frame=cap.read()
        if not ok:break
        assert frame.shape[:2]==(1160,width)
        i=len(means)
        view=frame[80:,left:]
        expected=cv2.imread(str(out/'Frames'/('%06d.jpg'%i)))
        diff.append(float(cv2.absdiff(view,expected).mean()))
        small=cv2.resize(view,(240,135),interpolation=cv2.INTER_AREA)
        means.append(float(small.mean()))
        if prev is not None:delta.append(float(cv2.absdiff(small,prev).mean()))
        prev=small
    cap.release()
    if len(means)!=n or min(means)<3. or max(diff)>8:
        raise RuntimeError('同步视频校验失败')
    (out/'Compare.new.mp4').replace(dest)
    return dict(videoFrames=n,firstSourceFrame=offset,videoHash=digest(dest),minBrightness=min(means),
                maxFrameChange=max(delta),peakMeanPixelError=max(diff),dimensions=[width,1160])
