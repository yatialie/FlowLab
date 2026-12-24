"""Synchronize the original RGB streams and unmodified UE game captures for local review."""
import os,sys,subprocess as sp
from pathlib import Path
import cv2
from PIL import Image, ImageDraw, ImageFont
from take import desktop, RUN, REVIEW, load, np, json
from functools import lru_cache

@lru_cache(None)
def font(px,weight):
    return ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts"/("msyhbd.ttc" if weight else "msyh.ttc")),px)

sky,amber,green,paper,gray = "#96cdff","#ffc689","#73ebcc","#f0f6fb","#adc4d5"
def bar(i,close,valid,obs,overlap):
    w,h=(2880,96) if close else (3840,192)
    panel=Image.new("RGB",(w,h),"#0e1a25")
    g=ImageDraw.Draw(panel)
    def label(x,y,title,color,px=38):
        g.rounded_rectangle([x+34,y-22,x+41,y+22],radius=3,fill=color)
        g.text((x+62,y-3),title,fill=color,font=font(px,True),anchor="lm")
    def value(x,y,t,col=gray,px=31):
        g.text((x-36,y-2),t,fill=col,font=font(px,False),anchor="rm")
    label(0,48,"主机原片" if close else "A    主机原片   /   iPhone LiDAR",sky)
    value(960 if close else 1920,48,f"F{i:03d}      {i/30:.2f} s",paper)
    if close:
        label(960,48,"UE   /   UI07",amber)
        label(1920,48,"UE   /   C01 个人手模",green)
        value(1920,48,"通用骨架")
        value(2880,48,"0.25×")
    else:
        label(1920,48,"B    副机原片   /   RGB",sky)
        value(3840,48,"时间已对齐" if overlap[i] else "两机尚未重叠")
        label(0,144,"UE 5.9    /    UI07   通用骨架",amber)
        label(1920,144,"UE 5.9    /    C01   个人手模",green)
        value(1920,144,"同一表演    ·    Contour8")
        info = ["主机检出" if obs[i,h] else "腕部推算" if valid[i,h] else "无输出" for h in (0,1)]
        value(3840,144,f"左手  {info[0]}      右手  {info[1]}")
    for x in ([960,1920] if close else [1920]):
        g.line((x,0,x,h),fill="#315266",width=2)
    return panel.tobytes()

def compose(src,close):
    original=desktop()
    old=original/"Performance-UE.mp4"
    new=src/"Performance-UE.mp4"
    assert (src/"Performance.ahp").read_bytes()!=(original/"Performance.ahp").read_bytes()
    for o in (src,original):
        info=json.loads((o/"Performance-sync.json").read_text())
        assert info["fullDecode"] and info["total"]==675 and info["blackFrames"]==0
    hands=load(src/"Hands.npz")
    overlap=load(RUN.parents[3]/"UI06/Runs/mapping.npz")["common"]
    inputs=[original.parent/"constant.mp4",old,new] if close else [original.parent/"constant.mp4",original/"Secondary.mp4",old,new]
    dest=REVIEW/("Heart-Slow.mp4" if close else "UE-Comparison-4K.mp4")
    lo,hi=(609,660) if close else (0,675)
    args=["ffmpeg","-nostdin","-loglevel","error","-n"]
    REVIEW.mkdir(parents=True,exist_ok=True)
    for file in inputs:
        v=cv2.VideoCapture(str(file))
        assert v.isOpened() and v.get(7)==675 and abs(v.get(5)-30)<.001
        v.release()
        args+=["-threads","2","-i",str(file)]
    if close:
        spec="2880x96"
        graph=""
        for n in range(3):
            roi="840:578:738:358" if n==0 else "1120:770:984:478"
            graph+=f"[{n}:v]trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS,crop={roi},scale=960:660:flags=lanczos,setsar=1,format=yuv420p[m{n}];"
        graph+="[3:v]format=yuv420p[top];[m0][m1][m2]hstack=inputs=3:shortest=1[images];[top][images]vstack=shortest=1,settb=1/30,setpts=4*N,tpad=stop_mode=clone:stop_duration=0.2,fps=30:round=up[v]"
    else:
        spec="3840x192"
        graph="".join(f"[{i}:v]setpts=PTS-STARTPTS,scale=1920:984:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad=1920:984:(ow-iw)/2:(oh-ih)/2:color=0x0a141c,setsar=1,format=yuv420p[m{i}];" for i in range(4))
        graph+="[4:v]format=yuv420p,split=2[t1][t2];[t1]crop=3840:96:0:0[a];[t2]crop=3840:96:0:96[b];[m0][m1]hstack=shortest=1[top];[m2][m3]hstack=shortest=1[bot];[a][top][b][bot]vstack=inputs=4:shortest=1[v]"
    count=(hi-lo)*(4 if close else 1)
    args+=["-f","rawvideo","-pix_fmt","rgb24","-s",spec,"-framerate","30","-i","pipe:0","-filter_complex_threads","4","-filter_complex",graph,"-map","[v]","-frames:v",str(count),"-an","-pix_fmt","yuv420p","-g","30"]
    args+=(["-c:v","libx264","-threads","5","-preset","veryfast","-crf","15"] if "--cpu" in sys.argv or close else ["-c:v","h264_nvenc","-preset","p4","-rc","vbr","-b:v","0","-cq","16"])
    args+=["-movflags","+faststart",str(dest)]
    with sp.Popen(args,stdin=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW) as proc:
        for i in range(lo,hi):
            proc.stdin.write(bar(i,close,hands["valid"],hands["obs"],overlap))
        proc.stdin.close()
        assert proc.wait()==0
    cap=cv2.VideoCapture(str(dest),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,3])
    assert abs(cap.get(5)-30)<.001 and cap.get(7)==count
    samples=[]
    for k in range(count):
        ok,im=cap.read()
        assert ok and im.shape[:2]==((756,2880) if close else (2160,3840))
        if close and k==(642-lo)*4+1:
            cv2.imwrite(str(REVIEW/"F642.jpg"),cv2.resize(im,(1920,504),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,96])
        samples.append([part.mean() for part in np.hsplit(im[im.shape[0]//2+96::16,::16],3 if close else 2)])
    assert not cap.read()[0] and np.min(samples)>5
    cap.release()
    print("PASS",dest.name,count,"frames",np.min(samples,0).round(1),flush=True)

if __name__=="__main__":
    compose(RUN/sys.argv[1],sys.argv[2]=="slow")
