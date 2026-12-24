"""Time-aligned marker export, with a skinned glTF stick model and a source overlay."""
import csv,json,struct,subprocess
import cv2,numpy as np
import imageio_ffmpeg

BODY=[(11,12),(11,13),(13,15),(12,14),(14,16),(11,23),(12,24),(23,24),(23,25),(25,27),(27,29),(29,31),(27,31),(24,26),(26,28),(28,30),(30,32),(28,32),(15,17),(15,19),(15,21),(16,18),(16,20),(16,22),(0,7),(0,8),(0,11),(0,12)]
HAND=[(k,k+1) for k in range(1,21) if k%4]+[(0,i) for i in range(1,21,4)]+[(5,9),(9,13),(13,17)]
def glb(path,data,body):
    pts=data["points_m"]*[1,-1,-1]
    valid=data["direct"]
    edges=BODY if body else HAND
    scene={"asset":{"version":"2.0","generator":"FlowLab CPU"},"scene":0,"scenes":[{"nodes":[]}],
           "nodes":[],"meshes":[],"skins":[],"bufferViews":[],"accessors":[]}
    binary=bytearray()
    def acc(x,kind,integer=False):
        x=np.ascontiguousarray(x,dtype="<u2" if integer else "<f4")
        assert np.isfinite(x).all()
        view=len(scene["bufferViews"])
        scene["bufferViews"].append(dict(buffer=0,byteOffset=len(binary),byteLength=x.nbytes))
        binary.extend(x.tobytes())
        binary.extend(b"\0"*(-len(binary)%4))
        scene["accessors"].append(dict(bufferView=view,componentType=5123 if integer else 5126,count=len(x),type=kind,
            min=np.atleast_1d(x.min(0)).tolist(),max=np.atleast_1d(x.max(0)).tolist()))
        return view
    anim=dict(samplers=[],channels=[])
    scene["animations"]=[anim]
    clock=acc(data["time"],"SCALAR")
    def node(**values):
        i=len(scene["nodes"]);scene["nodes"].append(values);return i
    def key(k,x,prop):
        anim["channels"].append(dict(sampler=len(anim["samplers"]),target=dict(node=k,path=prop)))
        anim["samplers"].append(dict(input=clock,output=acc(x,"VEC3"),interpolation="STEP"))
    for s,tag in enumerate(["Pose"] if body else ["Left","Right"]):
        good=valid[:,s]
        if not good.any():continue
        points=np.nan_to_num(pts[:,s])
        joints=[]
        for j in range(points.shape[1]):
            k=node(name=f"{tag}_{j:02d}",translation=points[0,j].tolist())
            joints.append(k);key(k,points[:,j],"translation")
        holder=node(name=tag,children=joints)
        key(holder,np.repeat(good[:,None],3,axis=1),"scale")
        scene["scenes"][0]["nodes"].append(holder)
        colors=[.06,.76,.58,1] if s==0 else [.95,.57,.18,1]
        mat=scene.setdefault("materials",[])
        mat.append(dict(doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=colors,metallicFactor=0,roughnessFactor=.75)))
        # Rods use unit skin weights on the two corresponding joints. All inverse bind matrices are identity.
        vertices=[];indices=[]
        for i,j in edges:
            for axis in np.eye(3)*(.009 if body else .0018):
                for bone,offset in [(i,-axis),(i,axis),(j,axis),(i,-axis),(j,axis),(j,-axis)]:
                    vertices.append(offset);indices.append([bone,0,0,0])
        attrs={"POSITION":acc(vertices,"VEC3"),"JOINTS_0":acc(indices,"VEC4",True),
               "WEIGHTS_0":acc([[1,0,0,0]]*len(indices),"VEC4")}
        scene["scenes"][0]["nodes"].append(node(name=tag+"_Lines",mesh=len(scene["meshes"]),skin=len(scene["skins"])))
        scene["skins"].append(dict(joints=joints,skeleton=holder))
        scene["meshes"].append(dict(primitives=[dict(attributes=attrs,material=len(mat)-1)]))
    scene["buffers"]=[dict(byteLength=len(binary))]
    header=json.dumps(scene,separators=(",",":"),allow_nan=False).encode()
    header+=b" "*(-len(header)%4)
    with path.open("wb") as out:
        out.write(struct.pack("<4sIII4s",b"glTF",2,28+len(header)+len(binary),len(header),b"JSON"))
        out.write(header);out.write(struct.pack("<I4s",len(binary),b"BIN\0"));out.write(binary)

def export(job,payload,body,fps,progress):
    xyz=payload["points_m"];uv=payload["uv"];valid=payload["direct"]
    edges=BODY if body else HAND
    glb(job/"motion.glb",payload,body)
    with (job/"motion.csv").open("w",newline="",encoding="utf-8-sig") as out:
        w=csv.writer(out)
        w.writerow(["frame","seconds","side","joint","source","u","v","x_m","y_m","z_m","depth_sample","pair_assisted"])
        for t,h in np.ndindex(valid.shape):
            for i in range(xyz.shape[2]):
                w.writerow([t,round(payload["time"][t],6),"pose" if body else "LR"[h],i,"direct" if valid[t,h] else "missing",
                    *(np.round(np.r_[uv[t,h,i],xyz[t,h,i]],6) if valid[t,h] else [""]*5),
                    int(np.isfinite(payload["palm_depth_m"][t,h])),int(payload["secondary"][t,h])])
    v=cv2.VideoCapture(str(job/"input.mp4"))
    v.set(cv2.CAP_PROP_ORIENTATION_AUTO,0 if "world_m" in payload else 1)
    proc=None
    try:
        for t in range(len(valid)):
            ok,im=v.read()
            if not ok:raise ValueError("预览解码失败。")
            if proc is None:
                h,w=im.shape[:2];ratio=min(1,1280/max(w,h));w,h=[max(2,round(k*ratio/2)*2) for k in (w,h)]
                cmd=[imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-v","error","-f","rawvideo","-pix_fmt","bgr24","-s",f"{w}x{h}",
                     "-framerate",str(fps),"-i","pipe:0","-an","-vcodec","libx264","-threads","3","-crf","18","-preset","veryfast",
                     "-pix_fmt","yuv420p","-movflags","+faststart",str(job/"preview.mp4")]
                proc=subprocess.Popen(cmd,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.PIPE)
            im=cv2.resize(im,(w,h))
            for side in np.flatnonzero(valid[t]):
                q=np.rint(uv[t,side]*[w,h]).astype(int)
                color=[(163,226,64),(49,175,255)][side]
                for i,j in edges:
                    cv2.line(im,tuple(q[i]),tuple(q[j]),color,3,cv2.LINE_AA)
                for x,y in q:cv2.circle(im,(x,y),3,(255,255,255),-1,cv2.LINE_AA)
            if not valid[t].any():cv2.putText(im,"No detection",(20,35),0,.7,(130,210,255),2)
            proc.stdin.write(im.tobytes())
            if t%20==0:progress(85+14*t/len(valid),"正在编码骨架回放…")
    finally:
        v.release()
        if proc:
            proc.stdin.close()
            if proc.wait()!=0:raise ValueError("预览编码失败。")
