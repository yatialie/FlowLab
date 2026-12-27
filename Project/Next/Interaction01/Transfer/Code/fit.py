"""Fit a world-space Contour8 performance from Vision v1 and two static solids."""
import argparse
import hashlib
import json
import struct
from collections import Counter
from pathlib import Path

import kinematics as k
from grasp import Solid, grip, smooth, mix, quat
from kinematics import np, Rot
from scipy.optimize import minimize


def save(path, data):
    payload=json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)
    with path.open("x", encoding="utf8") as f:
        f.write(payload)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def output(out, target, fps, pose, visible, hands, locks, status, reasons, review,support=None):
    n = len(visible)
    ahp = out/"Performance.ahp"
    k.export(ahp, hands, fps, review)
    owner = ["".join(s for s in "LR" if locks[s][i] and hands[s][2][i] and visible[i]) or None
             for i in range(n)]
    result = dict(version=1, fps=fps, frames=n, status=status, reasons=reasons,
                  rig=dict(ahp=ahp.name, space="world"),
                  object=dict(shape=target["shape"], size_cm=target["size_cm"],
                              color=target.get("color", [178,149,86]), pose=pose.tolist(),
                              visible=visible.tolist(), owner=owner),
                  hands={s:h[2].tolist() for s,h in hands.items()}, controls=dict(wait_frames=[]))
    if support is not None:
        result["support"]=support
    return result


def verify_output(out,clip,locks,stats):
    """Read back the actual simultaneous hands before publishing ownership."""
    from audit import decode,physical
    p,q,fps,error=decode(out/"Performance.ahp")
    if len(p)!=clip["frames"] or abs(fps-clip["fps"])>.002 or error>.01:
        raise ValueError("输出时钟或骨架不匹配")
    invalid=np.zeros((len(p),2),bool)
    folder=out/"Checks"
    folder.mkdir()
    # Validate in memory. Publish the checked geometry exactly once, after
    # duration filtering has finished changing the candidate ownership.
    physical(p,q,clip,None,invalid)
    # A failed geometric check can split an initially long enough hold into
    # isolated samples. Apply the same minimum duration to the survivors.
    for j,side in enumerate(k.SIDES):
        for b,e in k.runs(locks[side] & ~invalid[:,j]):
            if (e-b)/fps<.115:
                invalid[b:e,j]=True
    if invalid.any():
        for j,s in enumerate(k.SIDES):
            bad=invalid[:,j]
            stats[s]["labels"][bad]="world_conflict"
            locks[s][bad]=False
            for record in stats[s]["grips"]:
                taps=locks[s][record["first"]:record["last"]+1]
                if not taps.all():
                    record["accepted"]=False
                    record["acceptedFrames"]=int(taps.sum())
        clip["object"]["owner"]=["".join(s for s in "LR" if locks[s][i]) or None for i in range(len(p))]
        clip["status"]="partial"
        clip["reasons"].append(f"回读有 {int(invalid.any(1).sum())} 帧几何冲突、握距超限或持续时间不足，冲突手不接管。")
    summary=physical(p,q,clip,folder)
    if "support" in clip:
        # A plane inferred from the source supplies no corrective trajectory.
        # Keep a negative clearance visible to the reviewer.
        obj=summary["objectSupportMm"]
        if obj and obj["min"]<-.1:
            clip["status"]="partial"
            clip["reasons"].append("目标低端与估计支撑面有交叠，未据此改写轨迹。")
        for side in k.SIDES:
            hand=summary[side]["handSupportMm"]
            if hand and hand["min"]<-.1:
                clip["status"]="partial"
                clip["reasons"].append(side+" 手与估计支撑平面交叠，台面实际范围未知。")
    summary.update(frames=len(p),fps=fps,restTranslationMaxMm=error)
    save(folder/"summary.json",summary)


def wait_points(data,clip):
    """Optional E waits only within supported, still holds in an actual motion."""
    owner=np.array(clip["object"]["owner"],object)
    n,fps=data["n"],data["fps"]
    rows=data["doc"]["samples"]
    pos,rot=data["pos"],data["rot"]
    genuine=np.array([row["prop"]=="observed" for row in rows])
    # A single view reports all metric poses as estimates, even when the
    # image supplied the object measurement. Never upgrade it to observed.
    mono=data["doc"]["space"]=="estimated"
    visible=data["visible"]
    radius=float(np.linalg.norm(data["dst"].h))
    pad=max(2,round(fps*.15))
    reach=max(pad+1,round(fps*1.3))
    minimum_excursion=max(2.5,.16*radius)
    proposals=[]
    for key in ("L","R","LR"):
        direct=np.logical_and.reduce([data["obs"][s]["direct"] for s in key])
        tracked=np.logical_and.reduce([data["obs"][s]["good"] for s in key])
        for b,e in k.runs((owner==key) & visible & tracked):
            candidates=[]
            for i in range(b+pad,e-pad):
                w=slice(i-pad,i+pad+1)
                if not direct[i] or direct[w].mean()<.66:
                    continue
                if not mono and (not genuine[i] or genuine[w].mean()<.66):
                    continue
                # Evaluate displacement relative to the candidate. Composing
                # rotations in SO(3) makes this invariant to quaternion signs.
                lo,hi=i,i
                support=tracked & visible
                while lo>max(0,i-reach) and support[lo-1]:
                    lo-=1
                while hi<min(n-1,i+reach) and support[hi+1]:
                    hi+=1
                if lo>=i-pad or hi<=i+pad:
                    continue
                motion=Rot.from_matrix(rot[lo:hi+1] @ rot[i].T).magnitude()*radius
                extent=np.hypot(np.linalg.norm(pos[lo:hi+1]-pos[i],axis=1),motion)
                mid=i-lo
                before=float(np.max(extent[:mid-pad]))
                after=float(np.max(extent[mid+pad+1:]))
                if min(before,after)<minimum_excursion:
                    continue
                window=extent[mid-pad:mid+pad+1]
                local=float(np.percentile(window,90))
                speed=float(np.median(np.abs(np.diff(window)))*fps)
                if local>max(.85,.075*radius) or speed>12.:
                    continue
                score=local+.018*speed+.18*abs(2*i-b-e+1)/(e-b)
                candidates.append(dict(frame=int(i),owner=key,interval=[int(b),int(e-1)],
                            context=[int(i-pad),int(i+pad)],quality=float(score),driftP90Cm=local,
                            medianRadialSpeedCmS=speed,beforeCm=before,afterCm=after,
                            directHandShare=float(direct[w].mean()),directPropShare=float(genuine[w].mean()),
                            sourceSpace=data["doc"]["space"]))
            if candidates:
                proposals.append(min(candidates,key=lambda item:item["quality"]))
    selected=[]
    for mark in sorted(proposals,key=lambda item:item["quality"]):
        if len(selected)<3 and all(abs(mark["frame"]-q["frame"])>=fps*.65 for q in selected):
            selected.append(mark)
    selected.sort(key=lambda item:item["frame"])
    clip["controls"]["wait_frames"]=[item["frame"] for item in selected]
    return selected


def sources(hands, count, n, fps):
    """Hands.npz uses [L,R]. AHP1 uses [R,L]. Do not reorder their skeletons."""
    direct = np.zeros((n,2),bool)
    usable = direct.copy()
    hashes = []
    for i in range(count):
        folder = hands/str(i)/"UserRuns"
        files = list(folder.glob("Near-*/Export/Hands.npz"))
        if len(files)!=1:
            raise ValueError("每个输入机位需有唯一识别批次")
        file = files[0]
        ahp = file.with_name("Performance.ahp")
        raw = ahp.read_bytes()
        magic,version,nframes,bones,rate = struct.unpack_from("<4siiif",raw)
        if ((magic,version,nframes,bones)!=(b"AHP1",1,n,66) or abs(rate-fps)>.002
                or len(raw)!=32*(bones+1)+n*(bones*7+1)*4):
            raise ValueError("AHP1 骨架或时钟不匹配")
        if any(raw[32*(j+1):32*(j+2)].rstrip(b"\0")!=name.encode()
               for j,name in enumerate(k.stream.names)):
            raise ValueError("AHP1 骨序不匹配")
        with np.load(file,allow_pickle=False) as f:
            if f["valid"].shape!=(n,2) or f["obs"].shape!=(n,2) or abs(float(f["fps"])-fps)>.002:
                raise ValueError("8.2 时钟或手部掩码不匹配")
            ok = f["valid"].astype(bool)
            usable |= ok
            direct |= ok & f["obs"].astype(bool)
        hashes.append(dict(view=i,hands=sha(file),ahp=sha(ahp)))
    return usable, direct, hashes


def support_plane(request,capture,solid,pos,rot):
    """Validate an independently supplied support estimate. Never infer a release."""
    plane=capture.get("support")
    if (not plane or capture["space"]!="world" or len(request["views"])!=2
            or not all(len(view.get("pose",[]))==7 for view in request["views"])):
        return None
    if plane.get("source") not in ("estimated","provided"):
        return None
    normal=np.asarray(plane["normal"],float)
    distance=float(plane["offset_cm"])
    if (normal.shape!=(3,) or not np.isfinite(normal).all() or not np.isfinite(distance)
            or abs(np.linalg.norm(normal)-1.)>.001):
        return None
    normal=k.unit(normal)
    bottom=pos @ normal-solid.extent(normal @ rot)-distance
    free=np.array([r["prop"]=="observed" and all(r[s]["phase"]!=2 for s in "LR")
                   for r in capture["samples"]])
    count=max(3,int(np.ceil(capture["fps"]*.12)))
    for b,e in k.runs(free & (abs(bottom)<.8)):
        for i in range(b,e-count+1):
            section=slice(i,i+count)
            if (np.linalg.norm(np.ptp(pos[section],axis=0))<1.3 and np.ptp(bottom[section])<.75):
                return dict(normal=normal.tolist(),offset_cm=distance,source=plane["source"])
    return None


def fetch(job, vision, hands):
    request, capture = read(job),read(vision/"solve.json")
    if request.get("version")!=1 or capture.get("version")!=1:
        raise ValueError("仅接受版本 1")
    if capture["status"] not in ("ok","partial"):
        raise ValueError("视觉拒绝："+"，".join(capture.get("reasons",[])))
    rows, n, fps = capture["samples"],capture["frames"],float(capture["fps"])
    if n!=len(rows) or n<1 or not 1.<=fps<=240. or len(request["views"]) not in (1,2):
        raise ValueError("视频时钟或机位数量不匹配")
    if capture["space"] not in ("world","estimated") or (
            len(request["views"])==1 and capture["space"]!="estimated"):
        raise ValueError("无法确认空间来源")
    ok, direct, hashes = sources(hands,len(request["views"]),n,fps)
    target = request.get("target",request["source"])
    rgb = target.get("color",[178,149,86])
    if len(rgb)!=3 or not all(isinstance(c,int) and 0<=c<=255 for c in rgb):
        raise ValueError("颜色应为三个 0 至 255 的整数")
    src, dst = Solid(request["source"]),Solid(target)
    pose = np.tile([0.,0.,0.,0.,0.,0.,1.],(n,1))
    visible = np.zeros(n,bool)
    obs = {}
    for j,side in enumerate("LR"):
        obs[side]=dict(phase=np.full(n,-1),points=np.full((n,21,3),np.nan),
                       direct=direct[:,j],usable=ok[:,j])
    for i,r in enumerate(rows):
        if r["prop"] not in ("observed","estimated","missing"):
            raise ValueError("无法辨识物体来源")
        if r["prop"]!="missing" and r["pose"] is not None:
            v = np.asarray(r["pose"],float)
            if v.shape!=(7,) or not np.isfinite(v).all() or abs(np.linalg.norm(v[3:])-1.)>.005:
                raise ValueError("物体位姿无效")
            pose[i] = v
            visible[i] = True
        for side in k.SIDES:
            row = r[side]
            if row["hand"] not in ("observed","estimated","missing") or row["phase"] not in range(-1,5):
                raise ValueError("无法辨识手部来源或阶段")
            obs[side]["phase"][i] = row["phase"]
            if row["hand"]=="missing" or row["points"] is None:
                continue
            if len(row["points"])!=21:
                raise ValueError("手部应有 21 个点")
            for j,p in enumerate(row["points"]):
                if p is not None:
                    if len(p)!=3 or not np.isfinite(p).all():
                        raise ValueError("手点格式错误")
                    obs[side]["points"][i,j] = p
    pos,rot = pose[:,:3],Rot.from_quat(pose[:,3:]).as_matrix()
    for side,d in obs.items():
        d["points"][~d["usable"]] = np.nan
        p,q,a,good = k.measured(d["points"],side,fps)
        d.update(p=p,q=q,a=a,good=good,local=((p-pos)[:,None] @ rot)[:,0],
                 axes=rot.swapaxes(1,2) @ q)
    if not (visible.any() or any(d["good"].any() for d in obs.values())):
        raise ValueError("没有可用的手部或道具轨迹")
    support=support_plane(request,capture,src,pos,rot)
    return dict(src=src,dst=dst,target=target,doc=capture,fps=fps,n=n,obs=obs,
                pos=pos,rot=rot,visible=visible,sources=hashes,support=support)


def stable_runs(data, d):
    """No attachment when a putative hold contradicts the object's local frame."""
    n,fps=data["n"],data["fps"]
    tracked=d["good"] & data["visible"]
    phase=d["phase"]
    candidate=(phase==2) & tracked
    label = np.where(phase==-1,"unknown","free").astype("<U24")
    label[phase==1]="contact_candidate"
    label[phase==3]="release_candidate"
    label[phase==4]="withdraw"
    label[~tracked]="missing"
    label[candidate]="short"
    rel = d["local"]
    spread = np.zeros(n)
    turn = np.zeros(n)
    kept = np.zeros(n,bool)
    radius = max(1, round(fps*.055))
    for b,e in k.runs(candidate):
        idx = np.arange(b,e)
        lo,hi = np.maximum(idx-radius,b),np.minimum(idx+radius,e-1)
        spread[idx] = np.linalg.norm(rel[hi]-rel[lo],axis=1)
        arc = d["axes"][hi] @ d["axes"][lo].swapaxes(1,2)
        turn[idx] = np.degrees(Rot.from_matrix(arc).magnitude())
        enough = (spread[idx] <= 5.5) & (turn[idx] <= 48.)
        label[idx[~enough]]="relative_conflict"
        kept[idx] = enough
    pts = (d["points"]-data["pos"][:,None]) @ data["rot"]
    gap = data["src"].sdf(np.nan_to_num(pts,nan=1.e4)).min(1)
    spans = []
    for b,e in k.runs(kept):
        duration = (e-b)/fps
        if duration<.115:
            continue
        if np.median(gap[b:e]) > 5.5 or np.median(data["src"].sdf(rel[b:e]))>17.:
            label[b:e]="no_proximity"
            continue
        if not d["direct"][b:e].any():
            label[b:e]="extrapolated_only"
            continue
        label[b:e]="stable"
        spans.append((int(b),int(e)))
    return spans,label,spread,turn,gap


def solve_anchor(data,side,b,e):
    d = data["obs"][side]
    other = data["obs"]["R" if side=="L" else "L"]
    s = 1. if side=="R" else -1.
    p = np.median(d["local"][b:e],axis=0)
    q = k.proper(d["axes"][b:e].mean(0),-s)
    a = np.median(d["a"][b:e],axis=0)
    dual = other["good"][b:e] & (other["phase"][b:e]==2)
    approach = p+q[:,1]*6.
    if dual.sum()>(e-b)*.45:
        approach = np.median((d["local"][b:e]-other["local"][b:e])[dual],axis=0)
    normal = data["src"].side(approach,[0.,s,0.])
    # Both solids have a 180 degree symmetry. Choose the side tangent closest
    # to the observed palm. Only the hand frame changes, never the prop track.
    forward = np.cross(normal, [0.,0.,1.])*s
    frame = np.diag([1.,-1.,-1.]) if forward @ q[:,1] < 0 else np.eye(3)
    prior = frame @ p * data["dst"].h/data["src"].h
    solid=data["dst"]
    local_normal=frame @ normal
    along=frame @ forward
    if frame[2,2]<0:
        along=-along
    # Independent starts: reconstructed articulation, then neutral bind at
    # the centre of the selected side. If the first fit folds a digit into
    # the palm the second search has no such bias. Reuse only within this job.
    def candidates():
        yield grip(solid,side,prior,frame @ q,a,local_normal)
        cache=data.setdefault("bind_search",{})
        for search in (0,1,3,2):
            key=(side,*local_normal,search)
            if key not in cache:
                middle=-7.*along+local_normal*(solid.extent(local_normal)+3.)
                cache[key]=grip(solid,side,middle,k.axes(local_normal,along,side),
                                np.zeros(21),local_normal,search)
            w,m,angles,ray=cache[key]
            if solid.shape=="box":
                shift=np.clip((prior-w) @ along,-.55*solid.extent(along),.55*solid.extent(along))
                yield w+shift*along,m,angles,ray
            yield w,m,angles,ray
    best=None
    best_score=np.inf
    from audit import triangle_risk
    for w,m,angles,ray in candidates():
        position,basis=frame @ w,frame @ m
        pivots,axes=k.fk(position[None],basis[None],angles[None])
        surf=k.surface(pivots,axes)[0]
        dist=solid.sdf(surf)
        tips=np.array([dist[:k.N][k.SEG[:k.N]==j].min() for j in k.TIPS])
        hits=int(k.self_hits(pivots,axes)[0])
        risk=triangle_risk(surf,solid)
        # A single hand touching only one plane of a large object is not a
        # demonstrated grip. Opposed hands may brace it from opposite sides.
        nearest=[int(np.argmin(np.where(k.SEG[:k.N]==j,dist[:k.N],np.inf))) for j in k.TIPS]
        x=surf[nearest]
        eps=np.eye(3)*1.e-4
        normals=k.unit((solid.sdf(x[:,None]+eps)-solid.sdf(x[:,None]-eps)))
        opposition=float(np.min(np.where(tips[:4]<.20,normals[:4] @ normals[-1],1.)))
        allowed=bool(hits==0 and not risk and dist.min()>=0. and tips[-1]<.18 and min(tips[:4])<.18
                     and (opposition<.55 or dual.sum()>(e-b)*.45))
        loss=max(tips[-1],min(tips[:4])) + (0. if allowed else 100.) + (hits+risk)*.01
        if loss<best_score:
            best_score=loss
            best=(position,basis,angles,frame @ ray,tips,hits,risk,opposition,allowed)
        if allowed and loss<=.10:
            break
    return best


def smooth_clearance(p,ray,minimum,free,visible,fps):
    """Bounded minimum-curvature wrist correction. Never move a rigid frame."""
    correction=np.zeros(len(p))
    for b,e in k.runs(visible):
        if not np.any(minimum[b:e]>0.):
            continue
        mask=free[b:e]
        axis=ray[b:e]
        # Derivatives are evaluated on the corrected world wrist, including
        # the first rigid samples on either side of each unlocked interval.
        def objective(x):
            wrist=p[b:e]+axis*x[:,None]
            second=np.diff(wrist,n=2,axis=0)
            force=np.zeros_like(wrist)
            force[:-2]+=second
            force[1:-1]-=2.*second
            force[2:]+=second
            scale=(fps*.042)**4
            loss=.5*((x*x).sum()+scale*(second*second).sum())
            return loss,x+scale*(force*axis).sum(1)
        bounds=[(v,None) if ok else (0.,0.) for v,ok in zip(minimum[b:e],mask)]
        result=minimize(objective,minimum[b:e],jac=True,bounds=bounds,method="L-BFGS-B",
                        options=dict(maxiter=120,ftol=1.e-8))
        correction[b:e]=result.x
    return correction


def avoid(solid,centre,rot,P,Q,good,locked,fps,approach,weight,support):
    """Apply a smooth separating translation to all bones of the same hand."""
    p=P[:,0]
    free=good & ~locked
    ids=np.flatnonzero(free)
    ray=k.unit(k.smooth_runs(p-centre,good,.046*fps))
    # A pinch moves out along the *edge*, not along the diagonal from the
    # centre to the wrist. A diagonal shift can wedge one pad into a thin face.
    blend=smooth((weight-.08)/.56)
    ray=k.unit((1.-blend[:,None])*ray+blend[:,None]*approach)
    missing=np.linalg.norm(ray,axis=1)<.5
    ray[missing]=Q[missing,0,:,0]
    if support:
        up=np.asarray(support["normal"])
        vertical=ray @ up
        margin=p @ up-support["offset_cm"]
        ray=k.unit(ray+(np.maximum(.12-vertical,0.)*smooth((13.-margin)/7.))[:,None]*up)
    req=np.zeros(len(p))
    local_ray=(ray[:,None] @ rot)[:,0]
    for i in ids:
        v=(k.surface(P[i:i+1],Q[i:i+1])[0]-centre[i]) @ rot[i]
        if solid.sdf(v).min() < .02:
            req[i]=solid.shift(v,local_ray[i],.075)
    correction=smooth_clearance(p,ray,req,free,good,fps)
    # A nonconvex hand may meet the object again after a larger shift.
    # Recheck the actual skin, nails, and triangle interiors after smoothing.
    from audit import triangle_risk
    for i in ids:
        v=(k.surface(P[i:i+1],Q[i:i+1])[0]-centre[i]) @ rot[i]
        for margin in (.04,.09,.19,.36):
            candidate=v+local_ray[i]*correction[i]
            if solid.sdf(candidate).min()>.012 and triangle_risk(candidate,solid)==0:
                break
            correction[i]+=solid.shift(candidate,local_ray[i],margin)
    return correction[:,None]*ray


def grouped(spans,d,data):
    """Share the best supported contact fit across short speed outliers.

    Keep ownership off inside the outlier interval. A missing hand, change
    of side, or release always forces a new geometric search.
    """
    result=[]
    for b,e in spans:
        if result:
            start,end=result[-1][-1]
            prior=np.median(d["local"][start:end],axis=0)
            next_pos=np.median(d["local"][b:e],axis=0)
            if ((b-end)/data["fps"]<=.16 and d["good"][end:b].all()
                    and data["visible"][end:b].all() and (d["phase"][end:b]==2).all()
                    and k.unit(prior) @ k.unit(next_pos)>.74):
                result[-1].append((b,e))
                continue
        result.append([(b,e)])
    return result


def solve_hand(data,side):
    d = data["obs"][side]
    n,fps=data["n"],data["fps"]
    s=1. if side=="R" else -1.
    pos,rot = data["pos"],data["rot"]
    spans,labels,spread,turn,gap = stable_runs(data,d)
    good = d["good"]
    p,q,a = [d[x].copy() for x in ("p","q","a")]
    weight = np.zeros(n)
    approach = np.zeros((n,3))
    locked = np.zeros(n,bool)
    solid=data["dst"]
    records=[]
    for group in grouped(spans,d,data):
        ref_b,ref_e=max(group,key=lambda x:x[1]-x[0])
        wrist,basis,angles,ray,tip,hits,risk,oppose,accepted=solve_anchor(data,side,ref_b,ref_e)
        support=data.get("support")
        if accepted and support and solid.shape=="cylinder":
            # Axial symmetry permits searching the palm approach without
            # altering either the prop pose or the distances to its surface.
            normal=np.array(support["normal"])
            ids=np.concatenate([np.arange(b,e) for b,e in group])
            P,Q=k.fk(wrist[None],basis[None],angles[None])
            verts=k.surface(P,Q)[0]
            heights=pos[ids] @ normal-support["offset_cm"]
            local=normal @ rot[ids]
            best=np.inf
            for angle in np.linspace(-np.pi,np.pi,25):
                r=Rot.from_rotvec([0.,0.,angle]).as_matrix()
                clearance=(verts @ (local @ r).T).min(0)+heights
                # Do not make the wrist orbit the prop just to clear a
                # support estimate. The recorded approach remains a prior.
                reach=np.linalg.norm(d["local"][ids]-r @ wrist,axis=1)
                score=np.mean(np.maximum(0.,.025-clearance))+.16*np.mean(reach)+.2*abs(angle)
                if score<best:
                    best,axial=score,r
            wrist,basis,ray=axial @ wrist,axial @ basis,axial @ ray
            fits=(verts @ (local @ axial).T).min(0)+heights>=0.
            if not fits.any() or np.median(np.linalg.norm(d["local"][ids]-wrist,axis=1))>13.:
                accepted=False
        for b,e in group:
            records.append(dict(first=b,last=e-1,accepted=accepted,tipMm=(tip*10.).tolist(),
                                selfCrossings=hits,wristCm=wrist.tolist(),normal=ray.tolist(),
                                unresolvedTriangles=risk,contactNormalDot=oppose,fittedInterval=[ref_b,ref_e-1]))
            if accepted:
                locked[b:e]=True
            else:
                labels[b:e]="geometry_rejected"
        if not accepted:
            continue
        b,e=group[0][0],group[-1][1]
        # Limit each transition to its continuous stretch of evidence. The
        # wrist is blended in world space, the bends in their local frames.
        edge=max(1,round(.34*fps))
        lo,hi=b,e
        while lo>max(0,b-edge) and good[lo-1] and data["visible"][lo-1]:
            lo-=1
        while hi<min(n,e+edge) and good[hi] and data["visible"][hi]:
            hi+=1
        idx=np.arange(lo,hi)
        ref=np.clip(idx,b,e-1)
        near=smooth(1.-np.abs(idx-ref)/(edge+1.))
        take=(weight[idx]<1.) | (near==1.)
        idx,ref,near=idx[take],ref[take],near[take]
        # Maintain the contact plane until the fingertip pads have backed
        # away. A rapid unsupported turn fades toward the measured hand.
        angle=Rot.from_matrix(rot[idx] @ rot[ref].swapaxes(1,2)).magnitude()
        follow=smooth((near-.38)/.50)*smooth((1.10-angle)/.75)
        orient=mix(rot[ref],rot[idx],follow)
        release=smooth((1.-near)/.40)*min(4.,.40*solid.extent(ray))
        dest=pos[idx]+(orient @ (wrist+release[:,None]*ray)[...,None])[...,0]
        dest_rot=orient @ basis
        # Ease off the edge during a short speed disagreement. Only explicitly
        # supported frames have a constant transform and can claim ownership.
        for (_,left),(right,_) in zip(group[:-1],group[1:]):
            gap_mask=(idx>=left) & (idx<right)
            u=(idx[gap_mask]-left+1)/(right-left+1)
            dest[gap_mask]+=(orient[gap_mask] @ ray)*(.40*np.sin(np.pi*u)**2)[:,None]
        near=1.-(1.-near)**2
        ratio=near*(1.-weight[idx])/np.maximum(1.-weight[idx]*near,1.e-9)
        ratio[near==1.] = 1.
        p[idx]=(1.-ratio[:,None])*p[idx]+ratio[:,None]*dest
        q[idx]=mix(q[idx],dest_rot,ratio)
        a[idx]=(1.-ratio[:,None])*a[idx]+ratio[:,None]*angles
        approach[idx]=k.unit((1.-ratio[:,None])*approach[idx]+ratio[:,None]*(orient @ ray))
        weight[idx]=1.-(1.-weight[idx])*(1.-ratio)
    arm_dir=np.column_stack((np.ones(n),np.full(n,-.34*s),np.full(n,-.10)))
    fore=k.arm_frame(q,side,arm_dir)
    # Never change bone offsets. Reduce a conflicting free articulation only.
    strength=np.ones(n)
    ids=np.flatnonzero(good & ~locked)
    for factor in (1.,.75,.5,.25,0.):
        if not len(ids):
            break
        P,Q=k.fk(p[ids],q[ids],a[ids]*factor,fore[ids])
        bad=k.self_hits(P,Q)>0
        strength[ids]=factor
        ids=ids[bad]
    a*=strength[:,None]
    P,Q=k.fk(p,q,a,fore)
    table_shift=np.zeros_like(p)
    if data.get("support"):
        plane=data["support"]
        up=np.array(plane["normal"])
        need=np.zeros(n)
        for i in np.flatnonzero(good):
            low=(k.surface(P[i:i+1],Q[i:i+1])[0] @ up).min()
            need[i]=max(0.,plane["offset_cm"]+.01-low)
        conflict=locked & (need>0.)
        labels[conflict]="support_conflict"
        locked[conflict]=False
        axis=np.tile(up,(n,1))
        table_shift=axis*smooth_clearance(p,axis,need,good & ~locked,good,fps)[:,None]
        P+=table_shift[:,None]
        for record in records:
            mask=locked[record["first"]:record["last"]+1]
            if not mask.all():
                record.update(accepted=False,acceptedFrames=int(mask.sum()))
    push=avoid(solid,pos,rot,P,Q,good & data["visible"],locked,fps,approach,weight,data.get("support"))
    P+=push[:,None,:]
    return (P,Q,good),locked,dict(labels=labels,weight=weight,spread=spread,turn=turn,gap=gap,
            strength=strength,push=push,table_shift=table_shift,grips=records)


def generate(job,hands,vision,out):
    out.mkdir(exist_ok=False,parents=True)
    try:
        data=fetch(job,vision,hands)
        doc=data["doc"]
        n=data["n"]
        reasons=list(doc.get("reasons",[]))
        solved,locks,stats={}, {}, {}
        review=np.array([float(row["prop"]!="observed") for row in doc["samples"]])
        for side in k.SIDES:
            solved[side],locks[side],stats[side]=solve_hand(data,side)
            d=data["obs"][side]
            conflict=(d["phase"]==2) & ~locks[side]
            if conflict.any():
                reasons.append(f"{side} 手 {int(conflict.sum())} 帧的持有候选未获稳定几何支持。")
            review[conflict | ((~d["direct"]) & d["good"])]=1.
        if not data["visible"].all():
            reasons.append("道具缺失帧已隐藏。")
        any_hand=solved["R"][2] | solved["L"][2]
        if not any_hand.any():
            reasons.append("没有可用手部轨迹，仅输出道具诊断。")
        elif not data["visible"].any():
            reasons.append("没有可用道具轨迹，仅输出手部诊断。")
        elif not (any_hand & data["visible"]).any():
            reasons.append("手与道具没有在同一帧出现，无法认定接触。")
        elif not (any_hand & data["visible"] & (data["obs"]["L"]["direct"] |
                                                 data["obs"]["R"]["direct"])).any():
            reasons.append("共同可见时段缺少直接的手部观测。")
        if doc["space"]=="estimated" and not reasons:
            reasons.append("来源为空间估计。")
        status="partial" if reasons or doc["status"]=="partial" else "ok"
        pose=np.column_stack((data["pos"],quat(data["rot"])))
        clip=output(out,data["target"],data["fps"],pose,data["visible"],solved,locks,
                    status,reasons,review,data["support"])
        verify_output(out,clip,locks,stats)
        status=clip["status"]
        gates=wait_points(data,clip)
        save(out/"clip.json",clip)
        rows=[]
        for i,source in enumerate(doc["samples"]):
            row=dict(frame=i,prop=source["prop"],visible=bool(data["visible"][i]),
                     owner=clip["object"]["owner"][i])
            for s in k.SIDES:
                stat,d=stats[s],data["obs"][s]
                row[s]=dict(hand=source[s]["hand"],phase=int(d["phase"][i]),
                            visible=bool(d["good"][i]),observed8=bool(d["direct"][i]),
                            decision=str(stat["labels"][i]),rigid=bool(locks[s][i]),
                            localMotionCm=float(stat["spread"][i]),localTurnDeg=float(stat["turn"][i]),
                            sourceGapCm=float(stat["gap"][i]) if d["good"][i] and data["visible"][i] else None,
                            transition=float(stat["weight"][i]),articulation=float(stat["strength"][i]),
                            collisionShiftCm=stat["push"][i].tolist(),supportShiftCm=stat["table_shift"][i].tolist())
            rows.append(row)
        save(out/"evidence.json",dict(version=1,sourceSpace=doc["space"],frames=rows,waits=gates))
        manifest=dict(status=status,frames=n,sourceSpace=doc["space"],job=sha(job),
                      vision=sha(vision/"solve.json"),hands=data["sources"],waits=gates,
                      geometry="fixed bind plus shape-only contact fit",
                      inputs=dict(code={f.name:sha(f) for f in Path(__file__).parent.glob("*.py")}),
                      stats={s:dict(labels=dict(Counter(stats[s]["labels"].tolist())),
                              grips=stats[s]["grips"]) for s in k.SIDES},
                      outputs={name:sha(out/name) for name in ("Performance.ahp","clip.json","evidence.json",
                               "Checks/summary.json","Checks/geometry.csv","Checks/world_points.npz")})
        save(out/"manifest.json",manifest)
        return manifest
    except (KeyError,TypeError,ValueError,AssertionError,struct.error,OSError) as exc:
        if (out/"clip.json").exists() or (out/"Performance.ahp").exists():
            raise
        rejected=dict(version=1,status="rejected",reasons=[str(exc)])
        save(out/"rejected.json",rejected)
        return rejected


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("job","hands","vision","out"):
        parser.add_argument("--"+arg,type=Path,required=True)
    result=generate(**vars(parser.parse_args()))
    print(json.dumps(result,ensure_ascii=True,indent=2))
    raise SystemExit(3 if result["status"]=="rejected" else 0)
