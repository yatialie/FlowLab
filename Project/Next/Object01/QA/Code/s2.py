"""Independent Object01 S2 check. No Blender, GPU, UE or producer-side modules."""
import argparse
from qa_common import (ROOT, RESULTS, ASSETS, DIGITS, FLIP, Rotation, ahp, cols, digest, matrices,
                       named_dir, norm, np, read_json, require, spans, stats, table, video, write_report)
from scipy.sparse import csr_matrix


def skin_map():
    """Bind-space offsets for nonzero weights only. Right Contour8 skin, no sleeves/nails."""
    with np.load(ASSETS/"fine.npz",allow_pickle=False) as src:
        points, primary = src["V"], src["W"].argmax(axis=1)
    with np.load(ASSETS/"template.npz",allow_pickle=False) as src:
        base = np.vstack([np.zeros((2,3)),src["J"].reshape(15,3)])
    base = np.vstack([base,base[0],base[2:]])
    weights=np.load(ASSETS/"anatomic8.npy",allow_pickle=False)
    require(weights.shape==(len(points),33) and np.allclose(weights.sum(1),1.),"手模绑定不符")
    v,b=np.nonzero(weights)
    coeff=weights[v,b,None]*np.column_stack([(points[v]-base[b])*FLIP,np.ones(len(v))])
    rows=np.repeat(v,4)
    column=(b[:,None]*4+np.arange(4)).ravel()
    return csr_matrix((coeff.ravel(),(rows,column)),shape=(len(points),33*4)),primary


def geometry(p,q,valid,held,scale,bind):
    skin,label=bind
    n=len(valid)
    info,trace={},[]
    clearance=np.full(n,np.nan)
    overlap=np.full(n,np.nan)
    pad=np.full((n,5),np.nan)
    drift=np.full(n,np.nan)
    twist=np.full(n,np.nan)
    slip=np.full(n,np.nan)
    tip_world=np.full((n,5,3),np.nan)
    slope=.54*scale/10.6
    for i in np.flatnonzero(valid):
        xf=np.concatenate([q[i],p[i,:,:,None]],axis=-1).transpose(0,2,1).reshape(-1,3)
        v=skin@xf
        z=v[:,2]
        r=norm(v[:,:2])
        outer=3.8*scale+z*slope
        inner=scale*(3.53+.53*(z-.1)/10.5)
        gap=10*np.maximum.reduce([(r-outer)/np.hypot(1,slope),-z,z-10.6])
        clearance[i]=gap.min()
        overlap[i]=10*max(0.,np.minimum.reduce([outer-r,r-inner,z-.1,10.6-z]).max())
        for j,k in enumerate((16,4,7,10,13)):
            region=label==k
            pad[i,j]=gap[region].min()
            tip_world[i,j]=v[region].mean(axis=0)
    for start,last in spans(held&valid):
        part=slice(start,last+1)
        drift[part]=norm(p[part,0]-p[start,0])*10
        twist[part]=np.rad2deg(Rotation.from_matrix(q[part,0]@q[start,0].T).magnitude())
        slip[part]=norm(tip_world[part]-tip_world[start]).max(1)*10
    for k,m in (("all",valid),("held",valid&held),("transition",valid&~held)):
        f=np.flatnonzero(m)
        if not len(f):
            info[k]={"count":0}
            continue
        low=f[np.argmin(clearance[f])]
        info[k]=dict(count=len(f), minSkinMm=clearance[low], closestFrame=low,
                     peakShellOverlapMm=overlap[f].max(), shellOverlapFrames=spans(m & (overlap>0)),
                     padMinMm=dict(zip(DIGITS,pad[f].min(0))),padMaxMm=dict(zip(DIGITS,pad[f].max(0))))
    info.update(wristDriftMm=stats(drift),wristTwistDeg=stats(twist),distalCentroidDriftMm=stats(slip))
    info["entry"]=[dict(frame=i, relativeStepMm=norm(p[i,0]-p[i-1,0])*10 if i and valid[i-1] else None)
                   for i,_ in spans(held&valid)]
    for i in range(n):
        row=dict(frame=i,valid=int(valid[i]),held=int(held[i]),skinMm=clearance[i],shellMm=overlap[i],
                 wristDriftMm=drift[i],wristTwistDeg=twist[i],distalCentroidDriftMm=slip[i],
                 **dict(zip(DIGITS,pad[i])))
        trace.append({k:v if np.isfinite(v) else "" for k,v in row.items()})
    return info,trace


def runtime(folder, slot, source, target, motion, fps):
    """Validate every available sample. A short debug take never counts as full playback."""
    source_p,source_q=target
    meta=table(folder/"runtime.csv")
    n=len(meta)
    log=(folder/"Render.log").read_text(encoding="utf8",errors="ignore")
    require("mode=S2 side=right" in log and "-FromS2" in log, "实机非右手 S2 模式")
    require(f"O1 clip {source.as_posix()} " in log.replace("\\","/") and
            f"O1 DONE frames={n}" in log and "LogExit: Exiting." in log,"实载路径或完成记录不符")
    require(n<=len(motion) and (meta["slot"]==slot).all() and
            np.array_equal(meta["sensor"],np.arange(n)) and
            np.allclose(meta["clock_s"],np.arange(n)/fps,rtol=0,atol=1e-5),"实机帧序、时钟或档位不符")
    for key in ("valid","phase"):
        require(np.array_equal(meta[key],motion[key][:n]),f"实机 {key} 不符")
    dtype=np.dtype([("frame","<i4"),("bone","<f4",(66,7))])
    path=folder/"UE-pose.bin"
    data=np.fromfile(path,dtype=dtype)
    require(path.stat().st_size==n*dtype.itemsize and np.array_equal(data["frame"],np.arange(n)),"实机骨骼缺帧")
    raw=source.read_bytes()
    names=[raw[i:i+32].rstrip(b"\0").decode("ascii").lower() for i in range(32,2144,32)]
    require((folder/"bones.txt").read_text(encoding="utf-8-sig").lower().splitlines()==names,"实机骨序")
    rig=data["bone"][:,:33].astype(float)
    cup=cols(meta,"c")
    cm=matrices(cols(meta,"cq","xyzw"))
    p=(rig[:,:,:3]-cup[:,None])@cm
    q=cm[:,None].transpose(0,1,3,2)@matrices(rig[:,:,3:])
    valid=meta["valid"]==1
    held=meta["attached"]==1
    require(np.allclose(cols(meta,"w")[valid],rig[valid,0,:3],atol=.001), "腕部回读不一致")
    delta=norm(p-source_p[:n])*10
    delta[~valid]=np.nan
    angle=np.rad2deg(Rotation.from_matrix((q@source_q[:n].swapaxes(-2,-1)).reshape(-1,3,3)).magnitude())
    angle=angle.reshape(n,33)
    angle[~valid]=np.nan
    relative=cm.transpose(0,2,1)@matrices(cols(motion[:n],"q","xyzw"))
    start_offset=cup-cols(motion[:n],"d")
    summary=dict(folder=folder.name,frames=n,complete=n==len(motion),
                 positionOffsetCm=start_offset[0],offsetChangeMm=stats(norm(start_offset-start_offset[0])*10),
                 cupAngleDeg=stats(np.rad2deg(Rotation.from_matrix(relative).magnitude())),
                 streamDeltaMm=stats(delta),streamDeltaDeg=stats(angle),
                 attachedVsCandidateMismatch=spans(held!=(motion["phase"][:n]==2)),
                 sourceHashes={k:digest(folder/k) for k in ("runtime.csv","UE-pose.bin","Render.log","bones.txt")})
    receipt=folder/"Verified.json"
    summary["release"]="待测"
    if receipt.is_file():
        checked=read_json(receipt)
        paired=video(ROOT/"Deliveries/FlowLab-Object01/Clips"/(folder.name+".mp4"))
        require(checked["sha256"]==paired["sha256"] and n==checked["frames"]==paired["frames"] and
                fps==paired["fps"] and checked["attached_frames"]==int(held.sum()),"交付视频或时钟不符")
        summary.update(release="已核文件、计数与时钟", video=paired, engineErrors=checked["engine_errors"])
    return summary,(p,q,valid,held)


def evaluate(a):
    src=named_dir(RESULTS/"Grip",a.grip)
    manifest=read_json(src/"manifest.json")
    job=named_dir(RESULTS/"Capture",a.capture)
    stream,=job.glob("UserRuns/Near-*/Export/Performance.ahp")
    events=job/a.events
    require(events.resolve().parent==job.resolve() and events.name==a.events, "事件必须位于指定录入批次内")
    require(manifest["sourceHash"]==digest(stream)==digest(src/"Unadjusted.ahp") and
            manifest["eventHash"]==digest(events), "原始骨骼或事件版本不符")
    d=read_json(events)
    require(d["summary"]["Performance.ahp"]==digest(stream) and d["summary"]["input.mp4"]==digest(job/"input.mp4")
            and d["summary"]["Hands.npz"]==digest(stream.parent/"Hands.npz") and d["summary"]["side"]=="R",
            "事件来源不符")
    with np.load(stream.parent/"Hands.npz",allow_pickle=False) as hands:
        valid,obs=hands["valid"][:,1],hands["obs"][:,1]
    n=manifest["frames"]
    m=table(src/"S2Motion.csv",n)
    fps=manifest["fps"]
    require(np.array_equal(m["sensor_frame"],np.arange(n)) and np.allclose(m["time_s"],np.arange(n)/fps)
            and np.array_equal(m["valid"],valid) and len(d["frames"])==n,"S2 时钟或有效性不符")
    require(all(r["frame"]==i and r["phase"]==m["phase"][i] and r["valid"]==valid[i]
                and r["observed"]==obs[i] for i,r in enumerate(d["frames"])),"S2 事件轨道不符")
    held=m["phase"]==2
    delta=norm(np.diff(cols(m,"d"),axis=0,prepend=cols(m,"d")[:1]))*10
    result=dict(grip=a.grip,capture=a.capture,eventFile=a.events,sourceHash=digest(stream),
                eventHash=digest(events),motionHash=digest(src/"S2Motion.csv"),frames=n,
                observed=int(obs.sum()),estimated=int((valid&~obs).sum()),missing=int((~valid).sum()),
                held=spans(held),motionOutOfHold=spans((delta>1e-5)&~held),motion=spans(delta>1e-5),
                unknownWithGrip=spans((m["phase"]<0)&(m["grip"]>0)&valid),
                limits="Controlled grasp. Smooth tapered shell and skin vertices only. No nail, handle, trim, "
                       "triangle interiors or interframe guarantees. No contact labels or automatic lift accuracy.")
    bind=skin_map()
    tables={}
    offsets=[]
    for slot,(name,scale,play) in enumerate((("Normal",1.,a.normal),("Small",.8,a.small))):
        path=src/("S2A_"+name+".ahp")
        p,q,h=ahp(path)
        require(h["sha256"]==manifest["sizes"][name]["sha256"] and h["frames"]==n and
                abs(h["fps"]-fps)<.001,"适配流签名或时钟不符")
        p,q=p[:,0],q[:,0]
        require(np.array_equal(norm(p[:,0])<250.,valid), "无效手帧未移出或错误隐藏")
        evidence=table(src/(name+"_evidence.csv"),n)
        require(np.array_equal(evidence["phase"],m["phase"]),"手指来源表阶段不符")
        info,tables[name+".csv"]=geometry(p,q,valid,held,scale,bind)
        info.update(sha256=h["sha256"],radiusRatio=scale,
                    fingerWeightMax=evidence["video_joint_delta_weight"].max(),
                    videoFingerFrames=int((evidence["video_joint_delta_weight"]>0).sum()),
                    heldFingerWeightMax=evidence["video_joint_delta_weight"][held].max(initial=0))
        if play:
            folder=RESULTS/"UE"/play
            require(folder.resolve().is_relative_to(RESULTS/"UE"), "实机批次不在 UE 输出目录")
            proof,args=runtime(folder,slot,path,(p,q),m,fps)
            proof["geometry"],tables["UE_"+name+".csv"]=geometry(*args,scale,bind)
            info["runtime"]=proof
            offsets.append(proof["positionOffsetCm"])
        result[name]=info
    if len(offsets)==2:
        result["positionDeltaCm"]=offsets[1]-offsets[0]
    else:
        result["positionDeltaCm"]=None
    write_report(a.save,result,tables)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--grip",required=True)
    ap.add_argument("--capture",required=True)
    ap.add_argument("--events",default="events.json")
    ap.add_argument("--normal",help="正常杯径的 UE 回读目录，相对 Results/Object01/UE")
    ap.add_argument("--small",help="小杯径的 UE 回读目录")
    ap.add_argument("--save",help="QA 下的新批次，缺省只打印")
    try:
        evaluate(ap.parse_args())
    except (ValueError,KeyError,OSError,IndexError) as e:
        raise SystemExit(f"未完成核查 | {e}")
