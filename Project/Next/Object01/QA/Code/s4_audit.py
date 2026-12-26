"""Independent S4 review. Read S3 only for comparison. Never write into a previous batch."""
import argparse
import csv
from pathlib import Path

from qa_common import (ROOT, RESULTS, PROJECT, ahp, cols, matrices, named_dir, norm, np, read_json, require, stats,
                       spans, table, video, write_report)
from s3_audit import CASES, FPS, N, event_rows, flags, read_rows
from s3_boundary import BOUNDARY
from s3_metrics import compare_position, controls, one_to_one, support
from s3_origin import REF, UE, QA, sign, signatures, pose_rows
from s2 import geometry, skin_map


FROZEN = "51160a56d34c51b7aa74d92f08f5a632ab0fe654aa983229f22eb2df38a55245"
GRIP = RESULTS/"Grip/S4"
SHIFT = np.array([3.5,5.,0.])


def world_error(target, reference):
    require(target.shape==reference.shape==(N,3) and np.isfinite(target).all() and np.isfinite(reference).all(),
            "杯底坐标或参考长度异常")
    error=target-reference
    return dict(absoluteWorldMm=stats(norm(error)*10),deltaFromOriginMm=stats(norm(error-error[0])*10),
                netReturnMm=float(norm(target[-1]-target[0])*10))


def ledger():
    require(sign(QA/"S3/Review.md")==FROZEN,"S3 定稿签名变化，停止本次对比")
    old=read_json(QA/"S3Audit03/report.json")
    pair=RESULTS/"Capture/S3-AB"
    src=read_json(GRIP/"manifest.json")
    s=src["source"]
    require(src["status"]=="generated" and src["version"]=="S4" and src["frames"]==N and src["fps"]==FPS,
            "不是完整 S4 版本")
    require(s["boundaryHash"]==BOUNDARY==sign(RESULTS/"Capture/S3-Boundary/boundary.json"),"边界来源不符")
    require(s["pairHash"]==sign(pair/"series.csv")==old["capture"]["inputs"]["Results/Object01/Capture/S3-AB/series.csv"]
            and s["viewHashes"]==[old["capture"][k]["ingress"]["actorStream"]["sha256"] for k in "AB"],
            "未复用冻结的 S3 识别")
    require(s["codeHash"]==sign(PROJECT/"Grip/Code/cycle4.py") and
            s["s3FrozenHash"]==sign(PROJECT/"Grip/Code/cycle3.py"),"生成程序变化")
    require(src["motionHash"]==sign(GRIP/"Motion.csv") and src["eventHash"]==sign(GRIP/"motion_events.csv"),
            "运动或事件文件有变化")
    motion=table(GRIP/"Motion.csv",N)
    hand=table(GRIP/"ownership.csv",N)
    e=table(GRIP/"evidence.csv",N)
    for m in (motion,hand):
        require(np.allclose(m["time_s"],np.arange(N)/FPS,rtol=0,atol=1e-6),"时钟不一致")
    owner=flags(hand["attached"])
    fingers=flags(hand["finger_locked"])
    require(np.array_equal(owner,motion["phase"]==2) and np.array_equal(motion["phase"],e["target_phase"]),
            "绑定状态与动作阶段不符")
    b=read_json(RESULTS/"Capture/S3-Boundary/boundary.json")["result"]
    marks={x:b[x]["recommended_frame"] for x in ("attach","detach")}
    marks.update(departure=b["departure"]["frame"],return_=b["return_to_support"]["frame"])
    marks["return"]=marks.pop("return_")
    require(marks==src["ownership"] and spans(owner)==[[marks["attach"],marks["detach"]-1]],"接管时钟不符")
    with (GRIP/"motion_events.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==len(src["marks"]) and {r["event"]:int(r["frame"]) for r in rows}==src["marks"] and
            all(abs(float(r["time_s"])-int(r["frame"])/FPS)<1e-6 for r in rows),"手指事件时钟不符")
    streams={}
    for name in CASES:
        p,q,h=ahp(GRIP/(name+".ahp"))
        require(h["sha256"]==src["variants"][name]["sha256"] and h["frames"]==N and h["fps"]==FPS,
                "动作流与清单不符")
        streams[name]=(p[:,0],q[:,0])
    return old,streams,motion,dict(ownership=marks,fingerEvents=src["marks"],fingerLocked=spans(fingers),
        held=spans(owner),differentStates=spans(owner!=fingers),inputs=signatures([GRIP/x for x in
        ["manifest.json","Motion.csv","motion_events.csv","ownership.csv","evidence.csv"]]))


def validate_rounds(rows,raw,cup,control,take,valid,held):
    """Inspect accepted E-initiated cycles in order; do not join change-of-position test resets."""
    starts=[i for i,r in enumerate(rows) if r["key"].lower()=="e" and r["mode"]=="LIFT" and
            (not i or rows[i-1]["mode"] in ("READY","REST"))]
    result=[]
    for i,limit in zip(starts,starts[1:]+[len(rows)]):
        ends=[j for j in range(i,limit) if rows[j]["mode"]=="REST"]
        require(ends,"本轮没有回到静止状态")
        last=ends[0]
        s=slice(i,last+1)
        require(np.all(take[s]==take[i]) and any(x["mode"]=="PUT DOWN" for x in rows[s]),
                "一轮内发生换档或缺少放下")
        goal=SHIFT if take[i]>=2 else np.zeros(3)
        origin=goal+control[i]
        geometry_checks=support(cup[s],matrices(cols(raw[s],"cq","xyzw")),held[s],valid[s],
                                3.8*(.8 if take[i]%2 else 1.))
        released=np.flatnonzero(held[i:last]&~held[i+1:last+1])+i+1
        require(len(released)==1,"未能定位唯一解除挂接")
        j=int(released[0])
        result.append(dict(start=i,rest=last,take=CASES[take[i]],detach=j,detachSource=int(rows[j]["source_frame"]),
                           returnErrorMm=float(norm(cup[last]-origin)*10),worldCm=cup[last].tolist(),
                           stableAfterDetachMm=float(np.max(norm(cup[j:last+1]-cup[j])*10)),support=geometry_checks))
    require(len(result)==3,"三次落点未全部覆盖")
    return result


def game(case,motion,streams,bind,original,interactive_dir=None):
    require(case in (*CASES,"Play"),"未登记回放")
    play=case=="Play"
    if play:
        require(interactive_dir=="S4-Play","仅核已通知完成的 897 帧重录，首录 Incomplete01 保留")
    folder=named_dir(UE,interactive_dir if play else "S4-"+case)
    meta=video(folder/"UE.mp4")
    n=meta["frames"]
    require(meta["fps"]==FPS and n==(897 if play else N),"游戏视频时钟错误")
    log=(folder/"Render.log").read_text(encoding="utf-8-sig",errors="replace").replace("\\","/")
    require(all(x in log for x in ("-game","S4 READY",f"S4 DONE frames={n}","LogExit: Exiting.")) and
            ": Error:" not in log and ("-S4Replay" in log)!=play,"S4 运行模式、引擎错误或未结束")
    require("S4Player" in log and all((GRIP/(k+".ahp")).as_posix() in log for k in CASES),"实载工程或 AHP 路径不符")
    inputs=read_json(folder/"input.json")
    recorded={Path(item["Path"]):item["Hash"].lower() for item in inputs}
    require(len(recorded)==len(inputs) and all(recorded[GRIP/f]==sign(GRIP/f)
            for f in [*(x+".ahp" for x in CASES),"Motion.csv","motion_events.csv","ownership.csv"]),"输入签名异常")
    raw=table(folder/"runtime.csv",n)
    control=table(folder/"control.csv",n)
    rows=read_rows(folder/"control.csv")
    frames=np.atleast_2d(np.loadtxt(folder/"frames.csv",delimiter=","))
    require(len(frames)==n and np.array_equal(frames[:,0],np.arange(n)) and
            np.all(frames[:,2:4]==meta["size"]) and abs(frames[:,5:7]).max()<1e-4,"实机抓帧与相机不同步")
    ids=control["source_frame"].astype(int)
    take=control["take"].astype(int)
    require(np.array_equal(control["take"],take) and np.isin(take,range(4)).all() and
            np.array_equal(ids,control["source_frame"]) and np.all((0<=ids)&(ids<N)) and
            np.array_equal(ids,raw["sensor"]) and np.array_equal(raw["slot"],take%2) and
            np.allclose(raw["clock_s"],np.arange(n)/FPS,atol=1e-6,rtol=0),"运行帧、动作源帧或档位不符")
    if not play:
        require(np.array_equal(ids,np.arange(N)) and (take==CASES.index(case)).all(),"重放偏移或变速")
    valid=flags(raw["valid"])
    held=flags(raw["attached"])
    require(np.array_equal(held,flags(control["active"])) and np.array_equal(valid,flags(motion["valid"])[ids])
            and np.array_equal(motion["phase"][ids],raw["phase"]) and np.array_equal(raw["phase"],control["phase"])
            and np.array_equal(held,raw["phase"]==2),"游戏实际附着不符")
    poses=pose_rows(folder,n)[:,:33]
    verified=read_json(folder/"verified.json")
    require(verified["raw"]==sign(folder/"UE-pose.bin") and verified["movie"]==meta["sha256"] and
            verified["frames"]==n and verified["tag"]==folder.name,"UE 取证签名与视频或逐帧骨骼不一致")
    require(sign(REF/"A/bones.txt")==sign(folder/"bones.txt"),"骨序异常")
    cup=cols(raw,"c")
    wrist=cols(raw,"w")
    rotation=matrices(cols(raw,"cq","xyzw"))
    require(np.max(norm(poses[:,0,:3]-wrist))<.001,"腕部回读不符")
    local=(poses[:,:,:3]-cup[:,None])@rotation
    r=rotation[:,None].transpose(0,1,3,2)@matrices(poses[:,:,3:])
    ref=np.stack([streams[k][0] for k in CASES])[take,ids]
    error=norm(local-ref)*10
    error[~valid]=np.nan
    rest=np.stack([streams[k][1] for k in CASES])[take,ids]
    relative=r@rest.swapaxes(-2,-1)
    angle=np.degrees(np.arccos(((np.trace(relative,axis1=-2,axis2=-1)-1.)/2.).clip(-1,1)))
    angle[~valid]=np.nan
    info=dict(meta=meta,folder=folder.name,transferMm=stats(error),attached=spans(held),jumpMm=stats(raw["attach_delta_mm"]),
              transferDegrees=stats(angle),storedMeanPixelErrorMax=verified["peak_rgb_mae"],
              files=signatures([folder/k for k in ("runtime.csv","control.csv","UE-pose.bin","input.json","Render.log")]))
    pos=cols(motion,"d")[ids]
    if play:
        dock=table(folder/"dock.csv",n)
        require(np.array_equal(ids,dock["source_frame"]),"归位轨道不同步")
        info["rounds"]=validate_rounds(rows,raw,cup,pos,take,valid,held)
        info["keys"]=controls(rows)
        correction=np.stack([dock["dx_mm"],dock["dy_mm"],np.zeros(n)],axis=1)
        expected=pos+np.where((take>=2)[:,None],SHIFT[None,:],0.)+correction/10
        info["correctedCupResidualMm"]=stats(norm(cup-expected)*10)
        info["dockWeight"]=stats(dock["weight"])
        info["dockCorrectionMm"]=stats(norm(correction))
        info["dockStepMm"]=stats(norm(np.diff(correction,axis=0,prepend=correction[:1])))
        info["perSize"]={}
        trace=[{} for _ in range(n)]
        for name,scale in (("Normal",1.),("Small",.8)):
            active=(take%2==int(scale<1))
            if not active.any():
                continue
            g,detail=geometry(local,r,active&valid,active&held,scale,bind)
            info["perSize"][name]=g
            for i in np.flatnonzero(active):
                trace[i]=dict(detail[i],sourceFrame=ids[i],mode=rows[i]["mode"],take=int(take[i]),
                              appliedMm=norm(correction[i]),goalResidualMm=norm(cup[i]-expected[i])*10)
        info["supportByPreset"]=[]
        limits=np.r_[0,np.flatnonzero(np.diff(take))+1,n]
        for a,b in zip(limits[:-1],limits[1:]):
            physical=support(cup[a:b],rotation[a:b],held[a:b],valid[a:b],3.8*(.8 if take[a]%2 else 1.))
            info["supportByPreset"].append(dict(first=int(a),last=int(b-1),take=CASES[take[a]],
                freeSupportOK=physical["freeSupportOK"],floating=physical["floating"],belowTable=physical["belowTable"]))
        return info,None,trace
    scale=.8 if case in ("Small","Both") else 1.
    info["support"]=support(cup,rotation,held,valid,3.8*scale)
    info["targetErrorMm"]=stats(norm(cup-pos-(SHIFT if take[0]>=2 else np.zeros(3)))*10)
    info["events"]=event_rows(raw)
    info["score"]=one_to_one(event_rows(original),info["events"],FPS)
    info["geometry"],trace=geometry(local,r,valid,held,scale,bind)
    previous=table(UE/("S3-"+case)/"runtime.csv",N)
    def speed(p):
        return np.r_[np.nan,norm(np.diff(p,axis=0))*10]
    steps={"sourceStepMm":speed(cols(original,"w")),"s3StepMm":speed(cols(previous,"w")),
           "s4StepMm":speed(wrist)}
    evidence=table(GRIP/"evidence.csv",N)
    info["wristStepMm"]={k:stats(v) for k,v in steps.items()}
    oldcup=cols(original,"c")
    actual_lock=flags(table(GRIP/"ownership.csv",N)["finger_locked"])
    for i,row in enumerate(trace):
        row.update({k:float(v[i]) if i else "" for k,v in steps.items()})
        row.update({k:float(evidence[k][i]) for k in ("alignment","safety","free_joint_weight")})
        row.update(cupWorldErrorMm=float(norm(cup[i]-oldcup[i])*10),
                   fingerLock=int(actual_lock[i]))
    if case=="Normal":
        info["bottom"]=world_error(cup,cols(original,"c"))
        info["wristWorldMm"]=stats(norm(wrist-cols(original,"w"))*10)
    return info,dict(cup=cup,wrist=wrist,valid=valid,held=held,source=ids,eye=cols(raw,"eye_")),trace


def evaluate(save,cases,interactive_dir=None):
    require(save.startswith("S4") and not named_dir(QA,save).exists(),"需全新 S4* 输出目录")
    old,streams,motion,info=ledger()
    original=table(REF/"A/runtime.csv",N)
    previous=UE/"S3-Normal/runtime.csv"
    for k in CASES:
        p=UE/("S3-"+k)/"runtime.csv"
        require(sign(p)==old["cases"][k]["files"][p.relative_to(ROOT).as_posix()],"S3 原四档记录与旧版不匹配")
    report=dict(ledger=info,cases={},pending=[],errors=[],s3Frozen=FROZEN,
                s3Bottom=world_error(cols(table(previous,N),"c"),cols(original,"c")))
    results,files={},{}
    bind=skin_map()
    for name in (*CASES,"Play"):
        # Never inspect an unannounced folder, even to check if it exists.
        if not (bool(interactive_dir) if name=="Play" else name in cases):
            report["pending"].append(name)
            continue
        try:
            report["cases"][name],results[name],files[name+".csv"]=game(name,motion,streams,bind,original,interactive_dir)
        except (ValueError,OSError,KeyError,TypeError,IndexError) as e:
            report["errors"].append(dict(case=name,error=str(e)))
    for a,b in (("Normal","Offset"),("Small","Both")):
        if a in results and b in results:
            report[a+"Vs"+b]=compare_position(results[a],results[b],SHIFT)
    require(sign(QA/"S3/Review.md")==FROZEN,"旧报告已变化")
    write_report(save,report,files)
    return 1 if report["errors"] else 3 if report["pending"] else 0


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",required=True)
    parser.add_argument("--cases",nargs="+",choices=CASES,required=True,help="只填写已通知录制完成的档位")
    parser.add_argument("--interactive-dir",help="只在收到明确完成通知后指定唯一独立重录目录")
    args=parser.parse_args()
    raise SystemExit(evaluate(args.save,args.cases,args.interactive_dir))
