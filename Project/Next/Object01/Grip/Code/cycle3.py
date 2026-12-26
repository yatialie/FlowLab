"""S3. Map a complete observed cup interaction to separate rigid-body and hand tracks.

Inputs are Capture outputs, camera yaw estimates and a fixed target geometry library.
Incomplete clips produce a diagnostic only. Nothing here loads a UE scene or a QA log.
"""
import argparse
import csv
import json
from pathlib import Path

from model import N, R, WT, ahp, gap, matrices, np, rig
from fit import animate, export
from inspect_grip import digest, report, skincheck, unpack
from scipy.ndimage import gaussian_filter1d, median_filter
from transfer import FIELDS, csv_out


VARIANTS = {"Normal":(1., (0.,0.,0.)), "Small":(.8,(0.,0.,0.)),
            "Offset":(1., (3.5,5.,0.)), "Both":(.8,(3.5,5.,0.))}
EVENTS = {"touch":"touch_candidate", "grip":"stable_grip_candidate",
          "lift":"lift_candidate", "land":"set_down_candidate",
          "release":"release_candidate", "withdraw":"withdraw_candidate"}


class Incomplete(ValueError):
    """Insufficient evidence for a full pickup, return and withdrawal."""


def spans(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)


def put(path, value):
    with path.open("x",encoding="utf8") as out:
        json.dump(value,out,ensure_ascii=False,indent=2,allow_nan=False)


def smooth(v):
    u = np.clip(v,0.,1.)
    return u*u*(3.-2.*u)


def col(rows,key,dtype=float):
    return np.array([dtype(row[key]) if row.get(key) not in ("",None)
                     else np.nan if dtype==float else "" for row in rows])


def event_gate(rows):
    """Check observable transitions before accepting any animation as a full cycle."""
    t = col(rows,"time_s")
    if len(t)<2 or not np.isfinite(t).all() or (np.diff(t)<=0.).any():
        raise Incomplete("时间轴缺失或逆序")
    if not np.array_equal(col(rows,"frame"),np.arange(len(t))):
        raise Incomplete("视频帧错位")
    fps = round(1./np.median(np.diff(t)),3)
    if not 1. <= fps <= 240. or np.max(np.abs(t-np.arange(len(t))/fps))>.001:
        raise Incomplete("不支持非均匀时钟")
    tags = [set(r.get("events","").split("|")) for r in rows]
    indices = {name:[i for i,v in enumerate(tags) if code in v] for name,code in EVENTS.items()}
    absent = [k for k in indices if not indices[k]]
    if absent:
        raise Incomplete("缺少独立事件证据 " + ", ".join(absent))
    if any(len(indices[k])!=1 for k in ("lift","land")):
        raise Incomplete("一次只导出一个可核实拿放周期")
    mark = {"lift":indices["lift"][0],"land":indices["land"][0]}
    def before(key, limit):
        valid=[i for i in indices[key] if i<=limit]
        if not valid:
            raise Incomplete("拿起前缺少 "+key)
        return valid[-1]
    def after(key, limit):
        valid=[i for i in indices[key] if i>=limit]
        if not valid:
            raise Incomplete("放回后缺少 "+key)
        return valid[0]
    mark["grip"] = before("grip",mark["lift"])
    mark["touch"] = before("touch",mark["grip"])
    mark["release"] = after("release",mark["land"]+1)
    mark["withdraw"] = after("withdraw",mark["release"])
    if mark["land"]<=mark["lift"] or mark["grip"]==0:
        raise Incomplete("事件次序不完整")
    if any(mark["grip"]<i<mark["land"] for i in indices["release"]):
        raise Incomplete("悬空阶段发生离手，拒绝接回")
    phase = col(rows,"phase",int)
    source = col(rows,"hand_source",str)
    prop_src = col(rows,"object_source",str)
    if not set(source)<=set(["stereo","inferred","A","B","missing"]):
        raise Incomplete("未知手部来源")
    direct = np.isin(source,["stereo","A","B"])
    if not all(direct[mark[k]] for k in ("touch","release","withdraw")):
        raise Incomplete("缺乏手部可见的接触或离手，丢手不能算松手")
    if any(prop_src[mark[k]]!="stereo" for k in ("lift","land")):
        raise Incomplete("缺乏独立物体升降回读")
    delta = np.column_stack([col(rows,k) for k in ("dx","dy","dz")])
    clear = delta[:,2]
    a,b = mark["lift"],mark["land"]
    has_prop = np.isfinite(delta).all(1) & (prop_src!="missing")
    if (not has_prop[a] or not has_prop[b] or abs(clear[b])>1.25
            or not np.any(has_prop[:mark["touch"]] & (np.abs(clear[:mark["touch"]])<1.25))):
        raise Incomplete("未证实提起前和落桌时的支撑")
    elevated = has_prop & (prop_src=="stereo") & (clear>1.2)
    if elevated[a:b].sum()<max(2,int(.06*fps)):
        raise Incomplete("无持续抬高证据")
    if np.any(np.isin(phase[a:b],[0,3,4])):
        raise Incomplete("持有阶段存在矛盾的分离证据")
    for lo,hi in spans(~has_prop[a:b+1]):
        if (hi-lo+1)/fps>.15:
            raise Incomplete("物体轨迹长时间缺失")
    if not direct[mark["release"]:].any() or not direct[:mark["grip"]].any():
        raise Incomplete("缺少握取前或释放后的可见手部")
    return dict(t=t, fps=fps, mark=mark, phase=phase, delta=delta, has_prop=has_prop,
                direct=direct, source=source, prop_src=prop_src)


def preserve_pair(pair,meta,rows,out):
    """Keep calibrated video-only coordinates separate from any target modifications."""
    file=pair/"rays.npz"
    if digest(file)!=meta["artifacts"]["rays.npz"]:
        raise Incomplete("双目原始观测与摘要不匹配")
    with np.load(file,allow_pickle=False) as archive:
        time=archive["time"]
        points=archive["joints_cm"]
        rim=archive["object_cm"]
    if (points.shape!=(len(rows),21,3) or rim.shape!=(len(rows),3)
            or not np.allclose(time,col(rows,"time_s"),atol=.0001)):
        raise Incomplete("双目关节与候选时钟不匹配")
    values=np.column_stack([rim,points.reshape(len(rows),-1)])
    names=["rim","wrist"]+[name+str(i) for name in ("thumb","index","middle","ring","little")
                           for i in range(1,5)]
    csv_out(out/"Triangulated.csv",["frame","time_s"]+[name+"_"+axis+"_cm" for name in names for axis in "xyz"],
            [(index,t,*[float(k) if np.isfinite(k) else "" for k in row])
             for index,(t,row) in enumerate(zip(time,values))])
    return dict(rawHash=digest(file),points=int(np.isfinite(points).all(2).sum()),
                total=len(rows)*21,prop=int(np.isfinite(rim).all(1).sum()),
                output=digest(out/"Triangulated.csv"))


def smooth_runs(v, valid, sigma):
    out = v.copy()
    for a,b in spans(valid):
        if b-a>=3:
            clipped=median_filter(v[a:b],size=(3,1),mode="nearest")
            out[a:b]=gaussian_filter1d(clipped,sigma,axis=0,mode="nearest")
    return out


def cup_path(d):
    """Upright rigid prop. Keep the paired XY displacement and flatten grounded Z."""
    m, fps = d["mark"], d["fps"]
    a,b = m["lift"],m["land"]
    samples = d["delta"] @ d["horizontal"]
    keep = np.flatnonzero(d["has_prop"][a:b+1])+a
    curve = np.column_stack([np.interp(np.arange(a,b+1),keep,samples[keep,k]) for k in range(3)])
    curve = gaussian_filter1d(curve,.040*fps,axis=0,mode="nearest")
    # Map to a reachable work volume. Transfer direction and return position
    # are retained, not snapped to the initial XY location.
    scale = np.minimum(1.,np.array([14.,9.,15.])/np.maximum(.1,np.max(abs(curve),axis=0)))
    scale[:2] = min(scale[:2])
    curve *= scale
    curve[:,2] = np.maximum(0.,curve[:,2])
    # Blend into/out of the measured segment with zero end velocity. A
    # short Hermite ramp preserves the measured speed where it joins the clip
    # without a pop if the first above-table observation is already high.
    radius=min(max(2,round(.20*fps)),(len(curve)-1)//3)
    if radius>=2:
        for start in (curve,curve[::-1]):
            base=np.zeros(3) if start is curve else np.r_[start[0,:2],0.]
            x=(np.arange(radius)/radius)[:,None]
            slope=.5*(start[radius+1]-start[radius-1])*radius
            slope=np.clip(slope,-2.*abs(start[radius]-base),2.*abs(start[radius]-base))
            start[:radius]=base+smooth(x)*(start[radius]-base)+(x-1.)*x*x*slope
    curve[-1,2]=0.
    out = np.zeros_like(samples)
    out[a:b+1]=curve
    out[b+1:]=curve[-1]
    m["apex"] = int(a+np.argmax(curve[:,2]))
    if not a<=m["apex"]<b or out[b,2]!=0.:
        raise Incomplete("承托检查失败")
    return out,scale


def read_camera(job, meta, frame_count, fps, angle):
    matches=list(job.glob("UserRuns/Near-*/Export/Performance.ahp"))
    if len(matches)!=1:
        raise Incomplete("未找到唯一推理骨骼流")
    path=matches[0]
    file=path.with_name("Hands.npz")
    p,q,rate,rest_error=unpack(path)
    if len(p)!=frame_count or abs(rate-fps)>.002 or rest_error>.01:
        raise Incomplete("推理文件时钟或骨架不匹配")
    if meta.get("Hands.npz") and digest(file)!=meta["Hands.npz"]:
        raise Incomplete("双机解算与手型来源不一致")
    with np.load(file,allow_pickle=False) as loaded:
        seen=loaded["obs"][:,1].astype(bool)
        valid=loaded["valid"][:,1].astype(bool)
    if not np.array_equal(np.linalg.norm(p[:,0],axis=1)<250.,valid):
        raise Incomplete("手部缺失状态与骨骼流不符")
    rel=q[:,np.array(ahp.par[2:17])].swapaxes(-1,-2) @ q[:,2:17]
    xyz=R.from_matrix(rel.reshape(-1,3,3)).as_euler("xyz",degrees=True).reshape(frame_count,5,3,3)
    finger=np.c_[xyz[:,:4,0,0],xyz[:,:4,:,2].reshape(frame_count,12),xyz[:,4,0],xyz[:,4,1:,2]]
    basis=R.from_euler("z",angle,degrees=True).as_matrix() @ np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
    return dict(path=path,valid=valid,direct=seen&valid,local=finger, wrist=p[:,0]@basis.T,
                orientation=basis@q[:,0], digest=digest(path))


def observations(rows,d,views):
    m,fps=d["mark"],d["fps"]
    hold = (np.arange(len(rows))>=m["grip"]) & (np.arange(len(rows))<=m["land"])
    p = np.column_stack([col(rows,"wrist_"+axis+"_cm") for axis in "xyz"])@d["horizontal"]
    accurate=np.isfinite(p).all(1)
    source=np.where(accurate,"triangulated","missing").astype("<U24")
    source[accurate & (col(rows,"wrist_source",str)=="inferred")]="short_interpolation"
    wt=np.stack([v["valid"]*(.25+.75*v["direct"]) for v in views])
    valid=wt.sum(0)>0
    wt/=np.maximum(wt.sum(0),.01)
    finger=sum(v["local"]*w[:,None] for v,w in zip(views,wt))
    finger=smooth_runs(finger,valid,.027*fps)
    # Anchor monocular displacements in paired space only where both were
    # valid. Never use the camera-relative position as an absolute depth.
    offsets=[]
    for j,v in enumerate(views):
        shared=np.flatnonzero(accurate & v["direct"])
        if len(shared)>=3:
            candidate=v["wrist"]
            error=p[shared]-candidate[shared]
            correction=np.column_stack([np.interp(np.arange(len(rows)),shared,error[:,i]) for i in range(3)])
            estimate=candidate+correction
            use=~np.isfinite(p).all(1) & v["direct"]
            p[use]=estimate[use]
            source[use]="mono_"+str(j)
        pivot=np.flatnonzero(hold & v["direct"])
        if not len(pivot):
            pivot=np.flatnonzero(v["direct"])
        if not len(pivot):
            offsets.append(np.zeros((len(rows),3)))
            continue
        rel=v["orientation"] @ v["orientation"][pivot[0]].T
        offsets.append(R.from_matrix(rel).as_rotvec()*180/np.pi)
    angles=sum(angle*w[:,None] for angle,w in zip(offsets,wt))
    angles=smooth_runs(np.clip(angles,-35.,35.),valid,.042*fps)
    ids=np.flatnonzero(hold & accurate & d["has_prop"])
    if len(ids)<2:
        raise Incomplete("持握阶段缺少可配准双机腕位")
    anchor=np.median(p[ids]-(d["delta"][ids]@d["horizontal"]),axis=0)
    world=np.isfinite(p).all(1)
    p=smooth_runs(p,world,.045*fps)
    return dict(world=p-anchor,xyz=world,source=source,angles=angles,
                fingers=finger,valid=valid,weights=wt,anchor=anchor)


def align(d,h,cup):
    m,t=d["mark"],d["t"]
    idx=np.arange(len(t))
    locked=(idx>=m["grip"]) & (idx<m["release"])
    free=h["xyz"] & h["valid"]
    available=free | (locked & d["has_prop"])
    if not free[:m["grip"]].any() or not free[m["release"]:].any():
        raise Incomplete("缺少可重定向的靠近或撤手骨骼")
    first,last=np.flatnonzero(free)[[0,-1]]
    contact_start=t[m["grip"]]
    contact_end=t[m["release"]-1]
    duration=.48
    approach=smooth((t-max(t[first],contact_start-duration))/max(1e-4,min(duration,contact_start-t[first])))
    leave=smooth((min(t[last],contact_end+duration)-t)/max(1e-4,min(duration,t[last]-contact_end)))
    timing=np.minimum(approach,leave)
    # A spatial falloff centred on the interaction, bounded in time so the
    # original world-space free wrist is shared by every target variant.
    rel=np.nan_to_num(h["world"]-cup)
    distance=np.linalg.norm(rel,axis=1)
    spatial=smooth((18.-distance)/14.)
    warp=timing + .42*timing*(1.-timing)*(2.*spatial-1.)
    warp[locked]=1.
    warp[[first,last]]=0.
    grip=timing * (.78+.22*spatial)
    grip[locked]=1.
    grip[[first,last]]=0.
    phase=np.where(idx<m["touch"],0,np.where(idx<m["grip"],1,
                   np.where(locked,2,np.where(idx<m["withdraw"],3,4))))
    phase[~available]=-1
    return dict(available=available,free=free,warp=warp,grip=grip,phase=phase,
                locked=locked,first=int(first),last=int(last))


def pose_curve(closed, weights):
    grid = animate(closed,101)
    return np.stack([np.interp(weights,np.linspace(0.,1.,len(grid)),s) for s in grid.T],axis=1)


def safe_mask(settings, scale):
    """Test the actual fixed-length skinned hand as well as the separate nails."""
    ok = np.ones(len(settings),bool)
    if len(settings):
        clip=rig(settings)
        p,q,*_=ahp.resolve(clip)
        ok &= skincheck.run(skincheck.mtx(p,q),clip["valid"],threads=2)[:,:,0].sum(1)==0
        for j,m in enumerate(matrices(settings)):
            if ok[j]:
                v = WT @ m
                ok[j] = (gap(v,scale).min()>.014 and v[:,2].min()>.16
                         and not np.any((abs(v[:,0]) < .65*scale) & (v[:,1]<-3.34*scale)))
    return ok


def variants(d,h,cup,stage,templates):
    """One shared source-wrist world path; four different near-object targets."""
    n=len(cup)
    normal,small=templates
    w=stage["warp"][:,None]
    free=animate(normal)[0].copy()
    # Taper only unusually large excursions. A centimetre of nearby motion
    # maps almost one-to-one; poles and independent orientation remain fixed.
    extent=np.array([25.,18.,12.])
    observed=extent*np.tanh(np.nan_to_num(h["world"])/extent)
    free_world=free[:3]+observed
    free_world[:,2]=np.maximum(free_world[:,2],5.6)
    free_fingers=np.clip(h["fingers"],free[6:]-np.r_[np.ones(4)*8.,np.full(12,29.),np.full(5,22.)],
                         free[6:]+np.r_[np.ones(4)*8.,np.full(12,37.),np.full(5,22.)])
    open_shape=np.tile(free,(n,1))
    open_shape[:,:3]=free_world
    open_shape[:,3:6]+=h["angles"]*.65
    open_shape[:,6:]=free_fingers
    # Attenuate the same additive free-motion term across all conditions,
    # keeping the world pose identical anywhere the correction field is zero.
    base, extra = {}, {}
    for tag,(scale,shift) in VARIANTS.items():
        target=pose_curve(normal if scale==1. else small,stage["grip"])
        source=open_shape.copy()
        source[:,:3] -= cup+shift
        # Safe common unwarped reference offset if a projected source pose
        # intersects the object. Wrist and angles use independent safeguards.
        backup=np.tile(free,(n,1))
        backup[:,:3] += np.array([-7.,8.,1.]) - (cup+shift)
        rescue=smooth(w/.40)
        center=(1.-rescue)*backup + rescue*target
        base[tag]=center
        extra[tag]=(1.-w)*source+w*target-center
    alpha=stage["available"].astype(float)
    ids=np.flatnonzero(stage["free"] & ~stage["locked"])
    for strength in (1.,.8,.6,.4,.2,0.):
        if not len(ids):
            break
        bad=np.zeros(len(ids),bool)
        for tag,(scale,_) in VARIANTS.items():
            y=base[tag][ids]+extra[tag][ids]*strength
            bad |= ~safe_mask(y,scale)
        alpha[ids]=strength
        ids=ids[bad]
    # Smooth the acceptance envelope without creating unobserved keyframes.
    for k,active in ((alpha,stage["available"]), (alpha[::-1],stage["available"][::-1])):
        for j in range(1,len(k)):
            if active[j-1] and active[j]:
                k[j] = min(k[j], k[j-1]+4./d["fps"])
    solved={tag:base[tag]+extra[tag]*alpha[:,None] for tag in base}
    return solved,alpha


def counts(values):
    names,qty=np.unique(values,return_counts=True)
    return {str(k):int(m) for k,m in zip(names,qty)}


def diagnostics(path,folder,stage,scale,cup,base,source):
    idx = np.flatnonzero(stage["locked"])
    ok = stage["available"]
    info = report(path,folder,False,scale,idx,ok)
    p,q,*_=unpack(path)
    wrist=p[:,0]+cup+base
    pairs=np.flatnonzero(ok[:-1] & ok[1:])+1
    d=np.linalg.norm(wrist[pairs]-wrist[pairs-1],axis=1)*10.
    j=int(np.argmax(d))
    region = idx[ok[idx]]
    if not len(region):
        raise Incomplete("没有可复核的持握帧")
    anchor=p[region[0],0]
    delta=np.linalg.norm(p[region,0]-anchor,axis=1)*10.
    ang=R.from_matrix(q[region,0]@q[region[0],0].T).magnitude()*180./np.pi
    steps=[int(idx[0]),int(idx[-1])+1]
    step=[float(np.linalg.norm(p[k,0]-p[k-1,0])*10.) if ok[k] and ok[k-1] else None for k in steps]
    summary=dict(frames=len(ok),tracked=int(ok.sum()),driftMm=float(delta.max()),
                 relativeAngleDeg=float(ang.max()),maxStepMm=float(d[j]),maxStepFrame=int(pairs[j]),
                 attachStepMm=step[0],releaseStepMm=step[1], hold=info["hold"],
                 transition=info["transition"],sha256=digest(path))
    csv_out(folder/(path.stem+"_world.csv"),["frame","available","source","wx","wy","wz","cx","cy","cz"],
            [(i,int(ok[i]),source[i],*(wrist[i] if ok[i] else ["","",""]),*(cup[i]+base)) for i in range(len(p))])
    return wrist,summary


def produce(data,hands,out,library,extra):
    cup,scale = cup_path(data)
    stage=align(data,hands,cup)
    m=data["mark"]
    templates=[]
    for tag in ("Normal","Small"):
        with np.load(library/(tag+".npz"),allow_pickle=False) as f:
            templates.append(f["params"][-1])
    solved,alpha=variants(data,hands,cup,stage,templates)
    n=len(cup)
    quality=(1.-stage["warp"])*alpha*hands["valid"]
    master=dict(frames=n, fps=data["fps"],marks=m,source=extra,
                target=dict(coordinates="UE cm. Bottom origin, handle -Y. Upright assumption.",
                            scaleXYZ=scale.tolist(),supportHeight=0.,heldFingers="Contour8 geometric template"),
                handEvidence=counts(data["source"]),wristEstimate=counts(hands["source"]),
                propEvidence=counts(data["prop_src"]),output=int(stage["available"].sum()),
                heldConstraintOnly=int((~stage["free"]&stage["locked"]&stage["available"]).sum()),
                freeAngleFrames=int((quality>0).sum()),maxSourceAngleWeight=float(quality.max()),
                missing=int((~stage["available"]).sum()), first=stage["first"],last=stage["last"],
                objectAtRestEndCm=cup[-1].tolist(),peakCm=float(cup[:,2].max()),variants={})
    csv_out(out/"Motion.csv",FIELDS,[(i,data["t"][i],i,int(stage["available"][i]),0,stage["phase"][i],
              stage["grip"][i],*cup[i],0.,0.,0.,1.) for i in range(n)])
    csv_out(out/"motion_events.csv",["frame","time_s","event"],
            [(frame,data["t"][frame],event) for event,frame in sorted(m.items(),key=lambda kv:kv[1])])
    csv_out(out/"evidence.csv",
            "frame hand_observation wrist_source a_weight b_weight object_source source_phase target_phase grip alignment safety free_joint_weight".split(),
            [(i,data["source"][i],hands["source"][i],*hands["weights"][:,i],data["prop_src"][i],
              data["phase"][i],stage["phase"][i],stage["grip"][i],stage["warp"][i],alpha[i],quality[i])
             for i in range(n)])
    worlds = {}
    for tag,(factor,base) in VARIANTS.items():
        export(solved[tag],out/(tag+".ahp"),fps=data["fps"],available=stage["available"])
    for tag,(factor,base) in VARIANTS.items():
        worlds[tag],master["variants"][tag]=diagnostics(out/(tag+".ahp"),out/"Checks",stage,factor,cup,
                                                       base,hands["source"])
    far=(stage["warp"]==0.) & stage["available"]
    master["worldFreeFrames"]=int(far.sum())
    master["worldFreeDifferenceMm"]=float(max(np.linalg.norm(v[far]-worlds["Normal"][far],axis=1).max()
                                            for v in worlds.values())*10.)
    master["positionOnlyAtHoldCm"]=(worlds["Offset"][m["grip"]]-worlds["Normal"][m["grip"]]).tolist()
    master["status"]="generated"
    put(out/"manifest.json",master)
    return master


def generate(job_a,job_b,pair,library,out):
    out.mkdir(parents=True,exist_ok=False)
    try:
        series=pair/"series.csv"
        with series.open(encoding="utf-8-sig") as inp:
            rows=list(csv.DictReader(inp))
        data=event_gate(rows)
        meta=json.loads((pair/"summary.json").read_text(encoding="utf8"))
        if meta["side"]!="R" or meta["artifacts"]["series.csv"]!=digest(series):
            raise Incomplete("识别摘要未对应右手轨迹")
        yaw=float(meta["camera_a_yaw_deg"])
        data["horizontal"]=R.from_euler("z",yaw,degrees=True).as_matrix()
        views=[read_camera(job,meta["view_"+suffix],len(rows),data["fps"],
                           float(meta["camera_"+suffix+"_yaw_deg"])-yaw)
               for suffix,job in zip(("a","b"),(job_a,job_b))]
        hands=observations(rows,data,views)
        extra=dict(viewHashes=[v["digest"] for v in views],pairHash=digest(series),
                   pairedPath=str(series),cameraYawDeg=yaw,codeHash=digest(__file__),
                   measured=preserve_pair(pair,meta,rows,out))
        return produce(data,hands,out,library,extra)
    except (Incomplete,KeyError,OSError) as error:
        msg=dict(status="rejected", reason=str(error))
        put(out/"rejected.json",msg)
        return msg


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("job_a","job_b","pair","library","out"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    result=generate(**vars(args))
    print(json.dumps({k:v for k,v in result.items() if k!="variants"},indent=2,ensure_ascii=False))
    raise SystemExit(0 if result["status"]=="generated" else 3)
