"""S3 scoring only. No producer imports, time-offset search or fitting."""
from collections import defaultdict

from qa_common import DIGITS, TIPS, landmarks, norm, np, require, spans, stats


def one_to_one(reference, predictions, fps):
    """Identical hand, object and event type. Sorted interval matching maximises the number paired."""
    require(np.isfinite(fps) and fps>0, "帧率无效")
    def groups(events):
        result=defaultdict(list)
        for frame,hand,prop,kind in events:
            require(isinstance(frame,(int,np.integer)) and frame>=0 and hand and prop and kind,"事件缺少索引或类别")
            result[(hand,prop,kind)].append(frame)
        return result
    ref,pred=groups(reference),groups(predictions)
    matches=[]
    for key,values in ref.items():
        a,b=sorted(values),sorted(pred[key])
        i=j=0
        while i<len(a) and j<len(b):
            delta=(b[j]-a[i])/fps
            if abs(delta)<=2/30+1e-12:
                matches.append((int(a[i]),int(b[j]),*key))
                i+=1
                j+=1
            elif delta>0:
                i+=1
            else:
                j+=1
    den=len(reference)+len(predictions)
    return dict(reference=len(reference),predicted=len(predictions),hits=len(matches),
                missed=len(reference)-len(matches),extra=len(predictions)-len(matches),
                f1=2*len(matches)/den if reference else None,matches=matches)


def points(p, r):
    """Component-space right arm, wrist + finger chains, UE world centimetres."""
    # qa_common.landmarks maps the UE basis to camera axes. Invert that *fixed* conversion.
    return landmarks(p,r)[:,1,...][:,:,[0,2,1]]*[1,-1,-1]


def tracking(truth,predicted,inside,states):
    require(truth.shape==predicted.shape==(len(truth),21,3) and inside.shape==truth.shape[:2]
            and states.shape==(len(truth),) and np.isin(states,[0,1,2]).all(),"轨迹形状或状态错误")
    require(np.isfinite(truth).all(),"参考无效")
    solved=np.isfinite(predicted).all(-1)&(states[:,None]!=0)
    wrist_ok=solved[:,0]&inside[:,0]
    wrist=norm(truth[:,0]-predicted[:,0])*10
    wrist[~wrist_ok]=np.nan
    error=norm((truth[:,TIPS]-truth[:,:1])-(predicted[:,TIPS]-predicted[:,:1]))*10
    usable=solved[:,TIPS]&solved[:,:1]
    error[~usable]=np.nan
    expected=inside[:,TIPS]
    within=np.where(expected,error,np.nan)
    def summary(mask):
        n=int(mask.sum())
        hits=int(np.sum((error<20)&mask))
        return dict(expected=n,solved=int((mask&usable).sum()),hits=hits,rate=hits/n if n else None)
    return dict(wristMm=stats(wrist), wristExpected=int(inside[:,0].sum()),
                projected=summary(expected),full=summary(np.ones_like(expected,bool)),tipsMm=stats(within),
                perFinger={d:stats(within[:,j]) for j,d in enumerate(DIGITS)},
                states=dict(direct=int((states==2).sum()),estimated=int((states==1).sum()),
                            missing=int((states==0).sum())))


def displacement(truth,estimated,mask):
    """Same rim point; subtract the two separate F0 coordinates, never a fitted offset."""
    require(truth.shape==estimated.shape==(len(truth),3) and mask.shape==(len(truth),),"道具轨迹形状错误")
    ids=np.flatnonzero(mask&np.isfinite(estimated).all(1)&np.isfinite(truth).all(1))
    err=np.full(len(truth),np.nan)
    if len(ids) and ids[0]==0:
        err[ids]=norm((truth[ids]-truth[0])-(estimated[ids]-estimated[0]))*10
    return stats(err)


def support(cup,rot,held,valid,radius_cm,*,surface=-.005,bounds=(-40.55,36.55,-108.,108.)):
    """CupScene.cpp top slab, axis-aligned XY. Bottom ring clearance, including hidden-hand frames."""
    n=len(cup)
    require(n>1 and cup.shape==(n,3) and rot.shape==(n,3,3) and held.shape==valid.shape==(n,),
            "杯、手和姿态长度不一致")
    require(np.isfinite(cup).all() and np.isfinite(rot).all() and np.allclose(np.linalg.det(rot),1,atol=1e-5)
            and np.allclose(rot@rot.transpose(0,2,1),np.eye(3),atol=1e-5),"无效杯姿态")
    require(held.dtype==valid.dtype==bool,"附着状态必须为布尔值")
    radius=np.broadcast_to(radius_cm,(n,))
    require((radius>0).all() and np.isfinite(radius).all(),"杯底半径无效")
    axis=rot[:,:,2]
    gap=(cup[:,2]-surface)*10
    tilt_mm=radius*norm(axis[:,:2])*10
    bottom=gap-tilt_mm
    left,right,front,back=bounds
    outside=((cup[:,0]-radius<left)|(cup[:,0]+radius>right)|
             (cup[:,1]-radius<front)|(cup[:,1]+radius>back))
    drift=np.full(n,np.nan)
    for i,j in spans(~held):
        drift[i:j+1]=norm(cup[i:j+1]-cup[i])*10
    unsupported=(~held)&((np.abs(gap)+tilt_mm>1.)|outside|(axis[:,2]<=0))
    floating=(~held)&(bottom>1.)
    penetrating=bottom < -1.
    airborne=bottom>1.
    supported=(np.abs(gap)+tilt_mm<=1.)&~outside&(axis[:,2]>0)
    # An authoring state switch alone is not lift, landing or release.
    lifted=spans(airborne&held)
    release=np.flatnonzero(held[:-1]&~held[1:])+1
    rest=bool(len(release) and supported[release[-1]:].all() and not held[-1])
    return dict(floating=spans(floating),unsupported=spans(unsupported),belowTable=spans(penetrating),
                hiddenHeld=spans(held&~valid),unsupportedWhileHidden=spans(unsupported&~valid),
                awayWhileFree=spans(drift>1.), freeDriftMm=stats(drift),bottomClearanceMm=stats(bottom),
                lifted=lifted,release=release.tolist(),endingSupported=rest,
                supportedAtRelease=bool(len(release) and supported[release].all()),
                freeSupportOK=bool((~held).any() and not (unsupported|penetrating|(drift>1.)).any()),
                completeSupportCycle=bool(supported[0] and not held[0] and len(lifted)==1 and
                     len(spans(held))==1 and len(release)==1 and rest and
                     not (unsupported|penetrating|(drift>1.)|(held&~valid)).any()))


def compare_position(a,b,delta_cm):
    """Use unchanged world coordinates before approach, in hold and after release."""
    require(np.array_equal(a["held"],b["held"]) and np.array_equal(a["source"],b["source"]),"条件时间或附着段不一致")
    cup=b["cup"]-a["cup"]
    wrist=b["wrist"]-a["wrist"]
    valid=a["valid"]&b["valid"]
    held=a["held"]
    delta=np.asarray(delta_cm,dtype=float)
    require(delta.shape==(3,) and norm(delta)*10>1,"未指定可区分的目标变化")
    expected=norm(cup-delta)*10
    camera_shift=norm(b["eye"]-a["eye"])*10
    arm_shift=norm(wrist)*10
    locked_error=norm(wrist-delta)*10
    anchors=np.flatnonzero(held)
    if not len(anchors):
        return dict(state="不可评分",reason="没有持握段")
    pre=np.flatnonzero(valid&(np.arange(len(valid))<anchors[0]))
    post=np.flatnonzero(valid&(np.arange(len(valid))>anchors[-1]))
    if not len(pre) or not len(post) or not np.all(valid[held]):
        return dict(state="不可评分",reason="缺少共同有效的接近、持握或退手段")
    fixed=bool(arm_shift[pre[0]]<=1 and arm_shift[post[-1]]<=1)
    rigid=bool(np.max(locked_error[valid])<=1)
    good=(fixed and not rigid and np.max(locked_error[held])<=1 and
          np.max(expected)<=1 and np.max(camera_shift)<=1)
    return dict(state="符合" if good else "不符",wholeTranslation=rigid,
                freeFirstMm=float(arm_shift[pre[0]]),freeLastMm=float(arm_shift[post[-1]]),
                cameraChangeMm=stats(camera_shift),targetOffsetErrorMm=stats(expected),
                lockedErrorMm=stats(np.where(held,locked_error,np.nan)))


def controls(rows):
    """The Play clock may hold or restart. Record evidence of exercised keys, never infer manual input."""
    keys=[str(r["key"]).lower() for r in rows]
    mode=[str(r["mode"]).upper() for r in rows]
    require(len(rows)>1 and all(int(r["frame"])==i for i,r in enumerate(rows)),"按键记录断帧")
    toggle={k:[] for k in ("pick","put","view","size","offset","pause","reset","repeatE")}
    rejected=[]
    for i in range(1,len(rows)):
        before,after=rows[i-1],rows[i]
        key=keys[i]
        change=mode[i]!=mode[i-1]
        old,new=int(before["take"]),int(after["take"])
        if key=="e_ignored":
            if mode[i-1] in ("LIFT","PUT DOWN") or int(before["paused"]):
                toggle["repeatE"].append(i)
            else:
                rejected.append(i)
        elif key=="e":
            if mode[i-1] in ("READY","REST"):
                toggle["pick"].append(i)
                if mode[i]!="LIFT": rejected.append(i)
            elif mode[i-1]=="HOLD":
                toggle["put"].append(i)
                if mode[i]!="PUT DOWN": rejected.append(i)
            elif mode[i-1] in ("LIFT","PUT DOWN"):
                toggle["repeatE"].append(i)
                if change and mode[i] not in ("HOLD","REST"): rejected.append(i)
        elif key=="v":
            toggle["view"].append(i)
            if before["view"]==after["view"]: rejected.append(i)
        elif key in ("one","two","1","2"):
            if old%2!=new%2: toggle["size"].append(i)
            if new%2!=int(key in ("two","2")): rejected.append(i)
        elif key=="t":
            toggle["offset"].append(i)
            if new!=(old^2): rejected.append(i)
        elif key in ("spacebar","space"):
            toggle["pause"].append(i)
            if after["paused"]==before["paused"]: rejected.append(i)
        elif key=="r":
            toggle["reset"].append(i)
            if mode[i]!="READY" or int(after["source_frame"])!=0: rejected.append(i)
        if key in ("-","none","") and ((mode[i-1] in ("READY","HOLD","REST") and change)
                                           or (int(before["paused"]) and int(after["paused"]) and
                                               before["source_frame"]!=after["source_frame"])):
            rejected.append(i)
    return dict(exercised={k:len(v) for k,v in toggle.items()},missing=[k for k,v in toggle.items() if not v],
                unexpected=sorted(set(rejected)),manualInput="待单独核验")
