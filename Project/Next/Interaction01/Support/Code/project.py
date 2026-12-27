"""Optional bounded game-space projection of an existing Interaction01 clip.

Reads the public clip and its world AHP1 only. The input solver and the
source performance are not modified. The caller must confirm one finite
support patch; no table is inferred from the presence of a nearby wrist.
"""
import argparse
import csv
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

TRANSFER=Path(__file__).resolve().parents[2]/"Transfer/Code"
sys.path.insert(0,str(TRANSFER))
import kinematics as k
from kinematics import np, Rot
from grasp import Solid
from audit import decode, physical, transforms
from scipy.optimize import minimize
from scipy.ndimage import maximum_filter1d


def write(path,payload):
    text=json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)
    with path.open("x",encoding="utf8") as stream:
        stream.write(text)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def smooth_lower(lower,upper,fps):
    """Minimize displacement, first differences and second differences.

    The Hessian is positive definite and all constraints are scalar bounds.
    Fixed zeros exclude gaps, remote hands and unconfirmed support areas.
    """
    lower,upper=np.asarray(lower,float),np.asarray(upper,float)
    require(np.all(lower>=0.) and np.all(upper>=lower),"修正区间无解")
    if np.array_equal(lower,upper):
        return lower.copy()
    speed=(.030*fps)**2
    bend=(.056*fps)**4
    def objective(x):
        v=np.diff(x)
        a=np.diff(v)
        gradient=x.copy()
        gradient[1:]+=speed*v
        gradient[:-1]-=speed*v
        gradient[2:]+=bend*a
        gradient[1:-1]-=2.*bend*a
        gradient[:-2]+=bend*a
        return .5*(x @ x+speed*(v @ v)+bend*(a @ a)),gradient
    result=minimize(objective,lower,jac=True,method="L-BFGS-B",bounds=list(zip(lower,upper)),
                    options=dict(maxiter=500,ftol=1.e-12,gtol=1.e-7))
    require(result.success,"带界平滑求解未收敛")
    return np.clip(result.x,lower,upper)


def support(clip,confirm,radius,anchor,max_mm):
    require(confirm,"未主动确认同一有限支撑区域，不提供投影。")
    plane=clip.get("support") or {}
    require(plane.get("source") in ("provided","estimated"),"缺少可靠支撑面来源。")
    n=np.array(plane["normal"],float)
    d=float(plane["offset_cm"])
    require(n.shape==(3,) and np.isfinite(n).all() and np.isfinite(d)
            and abs(np.linalg.norm(n)-1.)<1.e-4,"支撑面法向或单位无效。")
    n=k.unit(n)
    require(np.isfinite(max_mm) and 0.<max_mm<=50.,"修正上限需在 0 至 50 毫米内。")
    obj=clip["object"]
    solid=Solid(obj)
    fps=float(clip["fps"])
    frames=int(clip["frames"])
    visible=np.asarray(obj["visible"],bool)
    pose=np.asarray(obj["pose"],float)
    require(1.<=fps<=240. and frames>0 and pose.shape==(frames,7) and np.isfinite(pose).all()
            and np.max(abs(np.linalg.norm(pose[:,3:],axis=1)-1.))<.001,"时钟或刚体位姿无效。")
    require(all(len(a)==frames for a in (visible,obj["owner"],clip["hands"]["R"],clip["hands"]["L"])),
            "可见性或控制权时钟不一致。")
    require(all(owner in (None,"L","R","LR") for owner in obj["owner"]),"控制权字段无效")
    require(visible.mean()>=.80 and all((e-b)/fps<=.35 for b,e in k.runs(~visible)),
            "连续丢失或累计缺失过多，无法确认同一接触区域。")
    pos=pose[:,:3]
    rot=Rot.from_quat(pose[:,3:]).as_matrix()
    bottom=pos @ n-solid.extent(n @ rot)-d
    require(bottom[visible].min()>=-max_mm*.1,"支撑面与物体冲突超出最大修正，不推演接触。")
    # At least one uninterrupted near-stationary unowned interval is
    # required, even if a caller passes the assertion flag.
    passive=np.array([v is None for v in obj["owner"]])
    width=max(3,round(.15*fps))
    rest=None
    for b,e in k.runs(visible & passive & (abs(bottom)<max_mm*.1)):
        for i in range(b,e-width+1):
            ids=slice(i,i+width)
            if (np.linalg.norm(np.ptp(pos[ids],axis=0))<1. and np.ptp(bottom[ids])<.45):
                rest=(int(i),int(i+width-1))
                break
        if rest:
            break
    require(rest is not None,"没有可复核的静止支撑候选段。")
    origin=(pos[rest[0]:rest[1]+1].mean(0) if anchor is None else np.asarray(anchor,float))
    require(origin.shape==(3,) and np.isfinite(origin).all(),"支撑区域中心无效。")
    origin=origin-(origin @ n-d)*n
    object_radius=float(np.linalg.norm(solid.h))
    radius=2.25*object_radius if radius is None else float(radius)
    require(np.isfinite(radius) and radius>object_radius,"支撑区域太小，不能保证容纳整个物体。")
    flat=pos-origin-((pos-origin) @ n)[:,None]*n
    inside=visible & (np.linalg.norm(flat,axis=1)+object_radius<=radius)
    require(inside[rest[0]:rest[1]+1].all(),"静置段不在确认的支撑区域。")
    require(not np.any(visible & ~inside & (bottom<-.01)),"支撑冲突超出所选区域，无法假定同一桌面。")
    need=np.where(inside,np.maximum(-bottom,0.),0.)
    # Limit smoothing to the vicinity of an actual correction and never
    # bridge a missing part of the animation.
    delta=np.zeros(frames)
    for b,e in k.runs(inside):
        upper=maximum_filter1d(need[b:e],size=1+2*round(.20*fps),mode="nearest")
        delta[b:e]=smooth_lower(need[b:e],upper,fps)
    return dict(n=n,d=d,origin=origin,radius=radius,rest=rest,gap=bottom,delta=delta,visible=visible,
                inside=inside,rot=rot,pos=pos,solid=solid,fps=fps)


def near_hands(data,clip,p,q):
    shift,role,dist={}, {}, {}
    tr=transforms(p,q)
    up=data["delta"]
    for j,side in enumerate(k.SIDES):
        available=np.asarray(clip["hands"][side],bool)
        linked=np.array([side in (x or "") for x in clip["object"]["owner"]])
        require(not (linked & (~available | ~data["visible"])).any(),"被隐藏对象不应接管。")
        gap=np.full(len(p),np.inf)
        for i in np.flatnonzero(available & (up>0.)):
            v=k.WT @ tr[i,33*j:33*(j+1)].transpose(0,2,1).reshape(-1,3)
            gap[i]=data["solid"].sdf((v-data["pos"][i]) @ data["rot"][i]).min()
        # The distance to a closed solid is 1-Lipschitz. A pad with less
        # than the proposed displacement plus clearance may be struck even
        # when its hand holds no ownership. Keep its pre-existing relation.
        guard=available & (up>0.) & (gap<=up+.12)
        nearby=available & (up>0.) & (gap<=up+2.4)
        fixed=guard | linked
        lo=np.where(fixed,up,0.)
        hi=np.where(fixed | nearby,up,0.)
        shift[side]=smooth_lower(lo,hi,data["fps"])
        role[side]=np.select((linked,guard,shift[side]>0.),("held","clearance","transition"),default="unchanged")
        dist[side]=gap
    return shift,role,dist


def bake(source,target,shift,normal):
    """Only the two forearm root XYZ fields may change. Preserve other bytes."""
    raw=bytearray(source.read_bytes())
    frames=np.frombuffer(raw,dtype="<f4",offset=32*67).reshape(-1,463)
    records=frames[:,1:].reshape(-1,66,7)
    for j,s in enumerate(k.SIDES):
        root=1+33*j
        records[:,root,:3]+=shift[s][:,None]*normal
    with target.open("xb") as f:
        f.write(raw)


def stats(values,mask):
    ids=np.flatnonzero(mask)
    if not len(ids):
        return None
    x=values[ids]
    return dict(min=float(x.min()),max=float(x.max()),p95=float(np.percentile(x,95)),
                peakFrame=int(ids[np.argmax(x)]),minFrame=int(ids[np.argmin(x)]))


def motion(points,valid,changed,fps):
    ids=np.zeros(len(points),bool)
    ids[1:-1]=valid[1:-1]&valid[:-2]&valid[2:]
    affected=maximum_filter1d(changed.astype(int),size=3)>0
    acc=np.zeros(len(points))
    acc[1:-1]=np.linalg.norm(np.diff(points,n=2,axis=0),axis=1)*fps**2*.01
    step=np.zeros(len(points))
    step[1:]=np.linalg.norm(np.diff(points,axis=0),axis=1)*10.
    return dict(transitionAccelerationMS2=stats(acc,ids & affected),allAccelerationMS2=stats(acc,ids),
                transitionStepMm=stats(step,np.r_[False,valid[1:]&valid[:-1]] & affected))


def inspect(folder,p,q,clip):
    folder.mkdir()
    report=physical(p,q,clip,folder)
    write(folder/"summary.json",report)
    with (folder/"geometry.csv").open(encoding="utf8") as f:
        rows=list(csv.DictReader(f))
    return report,rows


def compare(before,after):
    conflicts=[]
    require(len(before)==len(after),"复查时钟不匹配")
    for x,y in zip(before,after):
        for key in ("frame","side","hand_visible","object_visible","rigid"):
            require(x[key]==y[key],"有效状态发生改变。")
        for key in ("self_triangles","between_triangles","unresolved_triangles"):
            if int(y[key])>int(x[key]):
                conflicts.append([int(x["frame"]),x["side"],key])
        for key in ("skin_mm","nail_mm","support_gap_mm"):
            if x[key] and float(y[key])<min(0.,float(x[key]))-.001:
                conflicts.append([int(x["frame"]),x["side"],key])
    return conflicts


def run(path,out,same_support=False,patch_radius_cm=None,anchor_cm=None,max_correction_mm=25.):
    out.mkdir(parents=True,exist_ok=False)
    try:
        clip=json.loads(path.read_text(encoding="utf-8-sig"))
        require(clip["version"]==1 and clip["status"] in ("ok","partial")
                and clip["rig"]["space"]=="world","只接受世界空间 v1 播放数据。")
        source=path.with_name(clip["rig"]["ahp"])
        require(source.name=="Performance.ahp","输入骨架文件名必须为 Performance.ahp。")
        data=support(clip,same_support,patch_radius_cm,anchor_cm,max_correction_mm)
        p,q,fps,error=decode(source)
        require(error<.01 and len(p)==clip["frames"] and abs(fps-data["fps"])<.002,"骨骼或时钟不匹配。")
        before,old_rows=inspect(out/"Before",p,q,clip)
        shift,roles,dist=near_hands(data,clip,p,q)
        result=deepcopy(clip)
        n,d,delta=data["n"],data["d"],data["delta"]
        for i in np.flatnonzero(delta>0.):
            result["object"]["pose"][i][:3]=(data["pos"][i]+delta[i]*n).tolist()
        result["status"]="partial"
        result["reasons"]=["运行时指定同一估计支撑区域，属游戏假设。仅修正穿面与相关近场手部。"]
        result["reasons"]+=["输入记录："+msg for msg in clip.get("reasons",[])]
        target=out/"Performance.ahp"
        bake(source,target,shift,n)
        p2,q2,fps2,error2=decode(target)
        require(fps==fps2 and error==error2 and np.array_equal(q,q2),"骨长、旋转或时钟改变。")
        after,new_rows=inspect(out/"After",p2,q2,result)
        conflicts=compare(old_rows,new_rows)
        pos=np.asarray(result["object"]["pose"])[:,:3]
        actual=pos @ n-data["solid"].extent(n @ data["rot"])-d
        active=data["visible"]
        require(np.min(actual[data["inside"]])>=-1.e-7,"校验失败，支撑面仍被穿过。")
        report=dict(version=1,stage="optional_game_projection",sourceClip=digest(path),sourceAhp=digest(source),
                    fps=fps,frames=len(p),sameSupport=True,patchCenterCm=data["origin"].tolist(),
                    radiusCm=data["radius"],stationaryFrames=data["rest"],normal=n.tolist(),offsetCm=d,
                    maxAllowedMm=max_correction_mm,corrected=int((delta>0.).sum()),missing=int((~active).sum()),
                    maxCorrectionMm=float(delta.max()*10.),newConflicts=conflicts,
                    objectBefore=motion(data["pos"],active,delta>0.,fps),
                    objectAfter=motion(pos,active,delta>0.,fps),hands={})
        for label,gap in (("before",data["gap"]),("after",actual)):
            report[label]=dict(signedClearanceMm=stats(gap*10.,active),
                               belowMinus1mm=int((active & (gap<-.1)).sum()))
        for key in ("fps","frames","controls","hands","support"):
            require(result[key]==clip[key],"轨道状态或时序变化。")
        for key in ("visible","owner","shape","size_cm","color"):
            require(result["object"][key]==clip["object"][key],"道具状态变化。")
        for j,s in enumerate(k.SIDES):
            valid=np.array(clip["hands"][s],bool)
            start=j*33
            ids=slice(start,start+33)
            keep=(roles[s]=="held") | (roles[s]=="clearance")
            full=np.linalg.norm(p2[:,ids]-p[:,ids]-shift[s][:,None,None]*n,axis=-1)
            relative=np.linalg.norm((p2[:,ids]-pos[:,None])-(p[:,ids]-data["pos"][:,None]),axis=-1)
            error_mm=float(full.max()*10.)
            drift=float(relative[keep].max(initial=0.)*10.)
            require(error_mm<.002 and drift<.002 and np.array_equal(p[~valid,ids],p2[~valid,ids]),
                    "联动手掌、隐藏帧或骨架相对位移出现变化。")
            report["hands"][s]=dict(held=int((roles[s]=="held").sum()),clearanceGuard=int((roles[s]=="clearance").sum()),
                moved=int((shift[s]>0.).sum()),maxCorrectionMm=float(shift[s].max()*10.),
                protectedLocalChangeMm=drift,rigidErrorMm=error_mm,
                before=motion(p[:,start],valid,shift[s]>0.,fps),after=motion(p2[:,start],valid,shift[s]>0.,fps),
                originalRigid=before[s]["rigid"],outputRigid=after[s]["rigid"])
        with (out/"corrections.csv").open("x",encoding="utf8",newline="") as f:
            w=csv.writer(f)
            w.writerow("frame visible owner in_patch before_mm after_mm object_mm R_mm R_role L_mm L_role".split())
            for i in range(len(p)):
                w.writerow([i,int(active[i]),clip["object"]["owner"][i],int(data["inside"][i]),
                    data["gap"][i]*10. if active[i] else "",actual[i]*10. if active[i] else "",delta[i]*10.,
                    shift["R"][i]*10.,roles["R"][i],shift["L"][i]*10.,roles["L"][i]])
        report["ahp"]=digest(target)
        write(out/"projection.json",report)
        require(not conflicts,"产生新的手部冲突或未分离的三角面，拒绝发布动画。")
        write(out/"clip.json",result)
        print("partial",report["before"]["belowMinus1mm"],report["after"]["belowMinus1mm"],
              report["maxCorrectionMm"],"mm",out/"clip.json")
        return True
    except (ValueError,IndexError,KeyError,TypeError,OSError) as error:
        write(out/"rejected.json",dict(status="rejected",reason=str(error)))
        print("rejected",str(error))
        return False


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip",type=Path,dest="path",required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--same-support",action="store_true",help="Confirm one common finite support surface.")
    parser.add_argument("--patch-radius-cm",type=float)
    parser.add_argument("--anchor-cm",type=float,nargs=3)
    parser.add_argument("--max-correction-mm",type=float,default=25.)
    raise SystemExit(0 if run(**vars(parser.parse_args())) else 3)
