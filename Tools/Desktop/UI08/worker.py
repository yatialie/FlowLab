"""CPU marker extraction in an isolated child of the installed FlowLab workspace."""
import sys, os, json, csv, subprocess, traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
QUICK=ROOT/"Quick"
sys.path[:0]=[str(QUICK),str(HERE.parent),str(HERE)]
os.environ.update(MPLBACKEND="Agg",OMP_NUM_THREADS="2")
import cv2,numpy as np
from mediapipe.tasks.python import vision,BaseOptions
from mediapipe import Image, ImageFormat
import imageio_ffmpeg
os.environ.pop("IMAGEIO_FFMPEG_EXE",None)
cv2.setNumThreads(2)

def tracker(body):
    model=QUICK/("pose_landmarker_lite.task" if body else "hand_landmarker.task")
    base=BaseOptions(model_asset_buffer=model.read_bytes())
    if body:
        return vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(base_options=base,num_poses=1))
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=base,num_hands=4,
              min_hand_detection_confidence=.42,min_hand_presence_confidence=.46))

def check():
    import flask,scipy,webview
    assert Path(imageio_ffmpeg.get_ffmpeg_exe()).is_file()
    for body in [True,False]:
        with tracker(body) as model:
            model.detect(Image(image_format=ImageFormat.SRGB,data=np.zeros((192,256,3),np.uint8)))
    print("CPU detection ready")

if __name__=="__main__" and sys.argv[1]=="--check":
    check()
    sys.exit(0)

import zipfile,shutil,time as clock
from UI04.sensor import entries,table,check
from UI06.sync import UnsupportedPair
from alignment import align
from scipy.spatial.transform import Rotation

def save(name,data):
    temp=job/(name+".part")
    temp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding="utf8")
    for attempt in range(12):
        try:
            temp.replace(job/name)
            return
        except PermissionError:
            clock.sleep(.035)
    if name!="progress.json":
        temp.replace(job/name)
def progress(n,t):
    save("progress.json",dict(progress=int(n),text=t))

def phone():
    with zipfile.ZipFile(job/"input.zip") as pack:
        root,_=entries(pack)
        def get(key,maximum):
            item=pack.getinfo(root+key)
            check(item.file_size<=maximum,"录制包条目过大。")
            return pack.read(item)
        rows=table(get("odometry.csv",8<<20))
        check(2<=len(rows)<=5400,"手机拍摄长度应在 2 至 5400 帧之间。")
        times=np.array([float(r["timestamp"]) for r in rows])
        check(np.all(np.diff(times)>0),"录制包时间戳异常。")
        frames=[int(r["frame"]) for r in rows]
        base=np.loadtxt(get("camera_matrix.csv",4096).decode("utf-8-sig").splitlines(),delimiter=",")
        K=np.tile(base,(len(rows),1,1))
        od=np.array([[float(r[k]) for k in ("x","y","z","qx","qy","qz","qw")] for r in rows])
        for i,row in enumerate(rows):
            if row.get("fx"):
                fx,fy,cx,cy=(float(row[k]) for k in ("fx","fy","cx","cy"))
                K[i]=[[fx,0,cx],[0,fy,cy],[0,0,1]]
        info=pack.getinfo(root+"rgb.mp4")
        check(info.file_size<2**31,"录制视频过大。")
        with pack.open(info) as stream,(job/"input.mp4").open("wb") as out:shutil.copyfileobj(stream,out)
        # Stray Scanner may mark its first frame as pre-roll.
        v=cv2.VideoCapture(str(job/"input.mp4"))
        count=0
        while count<=len(rows) and v.grab():count+=1
        v.release()
        if count!=len(rows):
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-nostdin","-ignore_editlist","1",
                     "-i",str(job/"input.mp4"),"-map","0:v:0","-c:v","copy","-use_editlist","0",str(job/"all.mp4")],
                     check=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=240)
            (job/"all.mp4").replace(job/"input.mp4")
        return dict(time=times-times[0],frames=frames,K=K,root=root,R=Rotation.from_quat(od[:,3:]).as_matrix(),center=od[:,:3])
def depth(info,uv,valid):
    z=np.full(valid.shape,np.nan)
    with zipfile.ZipFile(job/"input.zip") as pack:
        for i,num in enumerate(info["frames"]):
            maps=[]
            for sub in ("depth","confidence"):
                key=info["root"]+sub+f"/{num:06}.png"
                try:
                    check(pack.getinfo(key).file_size<1024**2,"深度帧过大。")
                    data=pack.read(key)
                except KeyError:break
                check(data[:8]==b"\x89PNG\r\n\x1a\n" and data[16:24]==b"\0\0\1\0\0\0\0\xc0","深度帧尺寸错误。")
                maps.append(cv2.imdecode(np.frombuffer(data,np.uint8),-1))
            if len(maps)!=2:continue
            a,c=maps
            check(a is not None and c is not None and a.shape==c.shape==(192,256) and a.dtype==np.uint16,"深度图格式错误。")
            for h in np.flatnonzero(valid[i]):
                q=uv[i,h]
                pos=(q[[0,5,9,13,17]].mean(0)*[256,192]).astype(int)
                x,y=pos
                if not (2<=x<254 and 2<=y<190):continue
                win=np.s_[y-2:y+3,x-2:x+3]
                values=a[win][(c[win]>0)&(a[win]>150)&(a[win]<1300)]
                if len(values)>=9 and np.median(abs(values-np.median(values)))<16:z[i,h]=np.median(values)/1000
    return z

def infer(path,body,low,high,info=None):
    v=cv2.VideoCapture(str(path))
    v.set(cv2.CAP_PROP_ORIENTATION_AUTO,0 if info else 1)
    check(v.isOpened(),"无法解码视频，请尝试 H.264 MP4。")
    n=int(v.get(7))
    fps=float(v.get(5))
    check(0<n<=5400 and 1<=fps<=240,"请选择 1–5400 帧的有效视频。")
    check(v.get(3)*v.get(4)<=4096*3072,"分辨率过高，请先缩小视频。")
    shape=(1,33) if body else (2,21)
    frames=[];times=[]
    with tracker(body) as detector:
        for i in range(5401):
            ok,frame=v.read()
            if not ok:break
            h,w=frame.shape[:2]
            if i==0:size=[w,h]
            times.append(v.get(cv2.CAP_PROP_POS_MSEC)/1000)
            scale=min(1,1024/max(h,w))
            if scale<1:frame=cv2.resize(frame,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
            img=Image(image_format=ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
            det=detector.detect(img)
            landmarks=det.pose_landmarks if body else det.hand_landmarks
            world=det.pose_world_landmarks if body else det.hand_world_landmarks
            uv=np.full((*shape,2),np.nan);xyz=np.zeros((*shape,3));conf=np.zeros(shape[0]);scores=np.zeros(shape[0])
            for j,(points,metric) in enumerate(zip(landmarks,world)):
                side=0 if body else int(det.handedness[j][0].category_name=="Right")
                q=1. if body else float(det.handedness[j][0].score)
                data=np.array([[p.x,p.y] for p in points])
                rank=q if body else q*np.linalg.norm(data[9]-data[0])
                if rank<=scores[side]:continue
                scores[side]=rank;conf[side]=q
                uv[side]=data
                xyz[side]=np.array([[p.x,p.y,p.z] for p in metric])
            frames.append((uv,xyz,conf))
            if i%10==0:progress(low+(high-low)*min((i+1)/n,1),f"识别{ '副机' if low>10 else '主机'}　{i+1} / {n} 帧")
    v.release()
    check(1<len(frames)<=5400,"没有足够的有效帧。")
    if info:check(len(frames)==len(info["time"]),"视频帧数与雷达时间轴不匹配。")
    times=np.asarray(times)
    if not np.all(np.diff(times)>0):times=np.arange(len(frames))/fps
    uv,xyz,q=map(np.stack,zip(*frames))
    return dict(uv=uv,x=xyz*100,q=q,obs=q>0,time=info["time"] if info else times-times[0],size=size,fps=fps)

def unit(x):return x/np.linalg.norm(x,axis=-1,keepdims=True).clip(.000001)
def palm(x):
    y=unit(x[:,:,9]-x[:,:,0])
    z=unit(np.cross(x[:,:,5]-x[:,:,17],y))
    return np.stack([np.cross(y,z),y,z],-1)

def merge(a,b):
    # Only blend congruent local finger directions. Never import an auxiliary wrist or scale.
    j,common,stats=align(a,b)
    u=a["x"].copy(); v=b["x"][j]
    v=(v-v[:,:,:1])@palm(v)@palm(u).swapaxes(-2,-1)+u[:,:,:1]
    mask=common[:,None]&a["obs"]&b["obs"][j]&(a["q"]>.63)&(b["q"][j]>.68)
    used=np.zeros_like(mask)
    for start in range(1,21,4):
        dx=np.diff(u[:,:,start:start+4],axis=2)
        dv=np.diff(v[:,:,start:start+4],axis=2)
        good=mask&(((unit(dx)*unit(dv)).sum(-1)>.7).all(-1))
        delta=np.linalg.norm(dx,axis=-1,keepdims=True)*unit(.78*unit(dx)+.22*unit(dv))
        u[:,:,start+1:start+4][good]=(u[:,:,start:start+1]+np.cumsum(delta,axis=2))[good]
        used|=good
    if not used.any():raise UnsupportedPair("副机手型不一致，保留主机。")
    a["x"]=u
    return used,"副机辅助 "+str(int(used.sum()))+" 个手帧，估计时差 %.3f 秒"%stats["offset"]

def main():
    from exports import export
    progress(2,"读取视频与时间轴…")
    body=(job/"mode.txt").read_text()=="body"
    info=phone() if (job/"input.zip").exists() else None
    pair=(job/"secondary.mp4").exists()
    a=infer(job/"input.mp4",body,4,41 if pair else 78,info)
    valid=a["obs"]
    check(valid.any(),"没有检出目标。请让手或人体完整入画并改善光照。")
    used=np.zeros_like(valid);note=""
    if pair:
        try:
            b=infer(job/"secondary.mp4",False,42,78)
            used,note=merge(a,b)
        except (ValueError,RuntimeError,cv2.error,IndexError):
            traceback.print_exc()
            note="副机证据不足，已回退到主机。"
    xyz=a["x"]/100
    w,h=a["size"]
    coords=xyz.copy()
    z=np.full(valid.shape,np.nan)
    if not body:
        coords-=coords[:,:,:1].copy()
        if info:
            z=depth(info,a["uv"],valid)
            note+=" 采用掌面深度 "+str(int(np.isfinite(z).sum()))+" 个手帧。"
        origin=a["uv"][:,:,0]*[w,h]
        palmSize=np.linalg.norm((a["uv"][:,:,9]-a["uv"][:,:,0])*[w,h],axis=-1)
        focal=info["K"][:,None,0,0] if info else w*.8
        principal=info["K"][:,None,:2,2] if info else np.array([w/2,h/2])
        dist=np.where(np.isfinite(z),z,(focal*.085/palmSize.clip(1)).clip(.18,1.5))
        coords[:,:,0,2]=dist
        coords[:,:,0,:2]=(origin-principal)/np.asarray(focal)[...,None]*dist[...,None]
        coords[:,:,1:]+=coords[:,:,:1]
    coords[~valid]=np.nan
    payload=dict(points_m=coords,uv=a["uv"],direct=valid,secondary=used,palm_depth_m=z,time=a["time"])
    if info:
        payload.update(world_m=coords@info["R"][:,None].swapaxes(-1,-2)+info["center"][:,None,None],K=info["K"],R=info["R"],center_m=info["center"])
    np.savez_compressed(job/"motion.npz",**payload)
    progress(81,"生成骨架动画与预览…")
    export(job,payload,body,a["fps"],progress)
    save("summary.json",dict(done=True,progress=100,mode="全身" if body else "手部 + 深度" if info else "手部",
         fps=float(a["fps"]),frames=len(valid),detected=int(valid.any(1).sum()),sides=valid.sum(0).tolist(),note=note))

if __name__=="__main__":
    job=Path(sys.argv[1])
    try:main()
    except Exception as e:
        traceback.print_exc()
        save("progress.json",dict(error=str(e) if isinstance(e,ValueError) else "文件无法处理，请检查视频和本机诊断日志。"))
        sys.exit(1)
