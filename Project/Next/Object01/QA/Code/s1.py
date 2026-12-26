"""Object01 S1. Score a frozen RGB recognition run against independent UE references."""
import argparse
from pathlib import Path
import re

from qa_common import (ROOT, RESULTS, SIDES, TIPS, DIGITS, FLIP, ahp, cols, decoded_hashes, digest, landmarks,
                       matrices, named_dir, norm, np, read_json, require, runtime_pose, spans, stats, table,
                       video, write_report)
from reference import morning_reference, project, torch_reference


def read_run(job, source, vid):
    rgb = job/"input.mp4"
    facts = read_json(job/"run.json")
    inputs = list((job/"UserRuns").glob("Near-*/input.json"))
    require(len(inputs)==1, "录入批次不唯一")
    rec = read_json(inputs[0])
    folder = inputs[0].parent/"Export"
    config = read_json(job/"task.json")
    require(facts["exit"] == 0 and facts["fresh"] is True and not rec["normalized"], "非新任务或另有视频转换")
    require(Path(facts["source"]).resolve()==source.resolve() and facts["source_sha256"]==vid["sha256"],
            "任务输入与指定原片不一致")
    require(facts["worker"]==digest(ROOT/"Tools/Desktop/UI01/worker.py") and
            facts["engine"]==digest(ROOT/"Hands/AutoHands8/Tools/near_game82.py"), "识别入口签名变化")
    require(facts["config"]==config and config["mode"]=="hands" and config["preset"]=="near" and
            not config["movie"], "并非 RGB 近景任务")
    prior = config["fov"]
    if prior is not None:
        require(isinstance(prior,(float,int)) and 0<prior<180 and "--fov" in facts["command"] and
                float(facts["command"][facts["command"].index("--fov")+1])==prior, "未声明视角先验")
    require(all(Path(rec[k]).resolve()==rgb.resolve() for k in ("source","prepared")), "实际使用了其他输入")
    v = video(rgb)
    n = v["frames"]
    require(v["sha256"]==rec["hash"]==facts["input_sha256"] and n==rec["frames"]==rec["originalFrames"]
            and v["size"]==vid["size"]==[rec["width"],rec["height"]] and
            v["fps"]==rec["fps"]==vid["fps"], "识别任务帧数、签名、尺寸或帧率不一致")
    if facts["frames_from_start"] is None:
        require(v["sha256"]==vid["sha256"], "全片未原样复制")
        check = "identical file"
    else:
        require(n==facts["frames_from_start"]<=vid["frames"] and
                decoded_hashes(source,n)==decoded_hashes(rgb,n), "截取的前段逐帧像素不一致")
        check = "identical decoded pixel hashes for first N frames"
    log = (job/"recognition.log").read_text(encoding="utf-8-sig", errors="replace")
    commands = [s for s in log.splitlines() if s.startswith(">> ")]
    flags = re.compile(r"(/Reference/|/Auxiliary/|/Take03/|/Object01/QA/|/Object01/UE/|/Object01/Grip/|"
                       r"ue\.json|Pose\.csv|HandMesh\.f32|Camera\.csv|bones\.json|AN_Focus)", re.I)
    require(commands and str(rgb) in log and "OUTPUT_DIR" in log and
            not flags.search(log.replace("\\","/")), "日志缺失或出现评分输入，暂停计分")
    with np.load(folder/"Hands.npz",allow_pickle=False) as a:
        valid, observed = a["valid"], a["obs"]
        require(valid.shape==observed.shape==(n,2) and not (observed & ~valid).any(), "手状态与时间不符")
        require(abs(float(a["fps"])-v["fps"])<1e-4 and np.array_equal(a["size"],v["size"]), "手流时钟不符")
        state = np.where(valid,np.where(observed,2,1),0)
    p,q,header = ahp(folder/"Performance.ahp")
    require(prior is None or abs(header["hfov"]-prior)<.001, "导出视角与声明先验不符")
    require(header["frames"]==n and abs(header["fps"]-v["fps"])<1e-4 and
            abs(header["aspect"]-v["size"][0]/v["size"][1]) < .0001, "AHP 采样不符")
    predicted = landmarks(p,q)
    predicted[~valid] = np.nan
    with np.load(folder/"RigTargets.npz",allow_pickle=False) as targets:
        require(str(targets["side"])=="left,right" and str(targets["unit"])=="centimetres"
                and str(targets["order"])=="wrist,thumb,index,middle,ring,little", "骨架关键点顺序不符")
        diff = norm(predicted[valid]-targets["cm"][valid])*10
    require(np.isfinite(diff).all() and diff.max(initial=0)<.01, "AHP 骨骼重算与导出关键点不符")
    info = dict(video=v, check=check, range=[0,n-1], excludedTail=vid["frames"]-n,
                actorStream=header, exportPeakMm=float(diff.max()) if len(diff) else None,
                sha256={p.name:digest(p) for p in [job/"run.json",job/"recognition.log",inputs[0],
                         folder/"Hands.npz",folder/"RigTargets.npz",folder/"Performance.ahp"]},
                commandCount=len(commands), checks="fresh task, hashes, worker, engine, logged paths",
                staticHFovDeg=prior, mode="RGB + declared static FOV" if prior else "RGB with estimated FOV",
                isolationLimit="Not an OS-level file-access audit or full dependency attestation")
    return predicted, state, info


def counts(mask, state):
    return dict(total=int(mask.sum()), direct=int(((state==2)&mask).sum()),
                estimated=int(((state==1)&mask).sum()), missing=int(((state==0)&mask).sum()))


def angles(hand):
    bones = np.diff(hand[:,:,1:].reshape(len(hand),2,5,4,3),axis=3)
    dirs = bones / np.maximum(norm(bones)[...,None],1.e-12)
    return np.degrees(np.arccos(np.clip((dirs[:,:,:,1:]*dirs[:,:,:,:-1]).sum(-1),-1.,1.)))


def compare(reference, fov, pred, state, header, size):
    n = len(pred)
    ref = reference[:n]
    require(ref.shape==pred.shape==(n,2,21,3), "还原与参考形状不符")
    flags = state>0
    require(np.isfinite(pred[flags]).all(), "可用手帧存在非有限值")
    uv = project(ref,fov[:n],size)
    in_frame = ((uv>=0)&(uv<size)).all(-1)
    pix = norm(project(pred,header["hfov"],size)-uv)
    absolute = norm(pred-ref)*10
    rel = norm((pred[:,:,TIPS]-pred[:,:,:1])-(ref[:,:,TIPS]-ref[:,:,:1]))*10
    flex = abs(angles(pred)-angles(ref))
    report, rows = {}, []
    for h,side in enumerate(SIDES):
        s = state[:,h]
        mask = np.isfinite(ref[:,h,0]).all(-1)
        info = report[side] = dict(status=counts(np.ones(n,bool),s), direct=spans(s==2),
                                   estimated=spans(s==1), missing=spans(s==0))
        if not mask.any():
            info["reference"]="unavailable"
            continue
        wrist = in_frame[:,h,0]
        tips = in_frame[:,h,TIPS]
        vals = rel[:,h]
        hit = (vals<20.)
        info.update(wristProjected=spans(wrist), projectedWristStatus=counts(wrist,s),
                    tipsAll=dict(hits=int(hit.sum()),expected=int(mask.sum()*5)),
                    tipsProjected=dict(hits=int((hit&tips).sum()),expected=int(tips.sum()),
                                       solved=int((tips&flags[:,h,None]).sum())),
                    wristMm=stats(absolute[:,h,0]),wristProjectedMm=stats(np.where(wrist,absolute[:,h,0],np.nan)),
                    wristProjectedPx=stats(np.where(wrist,pix[:,h,0],np.nan)),tipWristRelativeMm=stats(vals),
                    tipAbsoluteMm=stats(absolute[:,h,TIPS]),tipProjectedPx=stats(np.where(tips,pix[:,h,TIPS],np.nan)),
                    curlAbsDeg=stats(flex[:,h]), digitMm={d:stats(vals[:,i]) for i,d in enumerate(DIGITS)})
        for i in range(n):
            row = dict(frame=i, side=side, state=int(s[i]), wristProjected=int(wrist[i]),
                       wristMm=absolute[i,h,0], wristPx=pix[i,h,0], tipsProjected=int(tips[i].sum()),
                       wristDepthErrorMm=(pred[i,h,0,2]-ref[i,h,0,2])*10,
                       tipsHit20=int(hit[i].sum()), **{d+"Mm":vals[i,j] for j,d in enumerate(DIGITS)},
                       **{d+"InFrame":int(tips[i,j]) for j,d in enumerate(DIGITS)})
            rows.append({k:("" if isinstance(v,float) and not np.isfinite(v) else v) for k,v in row.items()})
    if np.isfinite(ref).all():
        report["bothHandsHitAllTen"] = int((rel<20).all((1,2)).sum())
    report["limits"] = "In frame is geometry only. Tip positions are proxies. Missing counts as failure. No fitted alignment."
    return report,rows


def event_trace(path, pose, state, run, job):
    data = read_json(path)
    meta, frames = data["summary"], data["frames"]
    require(meta["side"]=="R" and len(frames)==len(pose)==len(state), "事件手侧或时间不符")
    require(meta["input.mp4"]==run["video"]["sha256"] and
            all(meta[k]==run["sha256"][k] for k in ("Performance.ahp","Hands.npz")), "事件来源不符")
    cup = cols(pose,"cup_")
    travel = norm(np.diff(cup,axis=0,prepend=cup[:1]))*10
    tracks=[p for p in job.parent.glob(job.name+"-*/track.csv") if digest(p)==meta["track.csv"]]
    require(tracks,"事件缺少对应的物体识别轨迹")
    init=read_json(tracks[0].with_suffix(".json"))
    require(init["sha256"]==run["video"]["sha256"] and init["frames"]==len(pose),"道具输入不符")
    records = []
    for i,r in enumerate(frames):
        require(r["frame"]==i and abs(r["time_s"]-i/run["video"]["fps"])<1.e-5 and
                r["valid"]==(state[i,1]>0) and r["observed"]==(state[i,1]==2), f"事件 F{i} 与导出不符")
        records.append(dict(frame=i, detectedPhase=r["phase"], predictedEvents="|".join(r["events"]),
                            gapInferred=int(r["gap_inferred"]), scenePhase=int(pose["phase"][i]),
                            carry=int(pose["carry"][i]), cupStepMm=travel[i], state=state[i,1]))
    locked = np.array([r["phase"]==2 for r in frames])
    return dict(sha256=digest(path), candidateGrip=spans(locked),trackBatches=[p.parent.name for p in tracks],
                manualInitFrame=init["initial_frame"], unknown=spans(np.array([r["phase"]<0 for r in frames])),
                candidateWhileCupStationary=spans(locked & (travel<=1.e-5)),
                candidateDuringMissingHand=spans(locked & (state[:,1]==0)),
                candidates=[[r["frame"],e] for r in frames for e in r["events"]],
                note="Manual initial ROI plus image inference. Neither carry nor movement is a contact label. F1 unavailable."),records


def transition_errors(pose, camera, ref, pred, state):
    """Evaluate at existing carry changes only. The scorer never moves or refits predictions."""
    axes=matrices(cols(camera,"q","xyzw"))[:,:,[1,2,0]]*FLIP
    world=np.einsum("nij,nj->ni",axes,pred[:,1,0])+cols(camera,"eye_")
    cup=cols(pose,"cup_")
    local=np.einsum("ni,nij->nj",world-cup,matrices(cols(pose,"cup_q","xyzw")))
    out=[]
    for i in np.flatnonzero(np.diff(pose["carry"]))+1:
        item=dict(frame=i,states=state[i-1:i+1,1])
        if np.isfinite(local[i-1:i+1]).all():
            item.update(predictedWorldStepMm=norm(world[i]-world[i-1])*10,
                        predictedCupRelativeStepMm=norm(local[i]-local[i-1])*10,
                        wristErrorMm=norm((pred-ref)[i-1:i+1,1,0])*10,
                        cameraDepthErrorMm=(pred-ref)[i-1:i+1,1,0,2]*10)
        out.append(item)
    return out


def verify_runtime(folder, run, source_dir):
    """Require the separate UE recording receipt to name this exact stream and input."""
    receipt=read_json(folder/"Verified.json")
    hashes={Path(k).as_posix():v for k,v in receipt["sha256"].items()}
    stream, = source_dir.glob("UserRuns/Near-*/Export/Performance.ahp")
    exe=ROOT/"Hands/AutoHands8/Player/Windows/NightShift/Binaries/Win64/NightShift.exe"
    for p in (source_dir/"input.mp4",stream,exe,folder/"UE/poses.bin",folder/"UE.mp4"):
        require(hashes[p.resolve().relative_to(ROOT).as_posix()]==digest(p), f"UE 实载文件不符 {p.name}")
    v=video(folder/"UE.mp4")
    log=(folder/"engine.log").read_text(encoding="utf8",errors="replace").replace("\\","/")
    require(stream.resolve().as_posix() in log and "HANDS: saved" in log and
            "LogExit: Exiting." in log and "-game" in log, "无记录证实独立 UE 实载该骨骼流")
    require(v["frames"]==receipt["frames"]==run["video"]["frames"] and
            abs(v["fps"]-run["video"]["fps"])<.001 and abs(receipt["hfov"]-run["actorStream"]["hfov"])<.001,
            "UE 回放与原片时钟不符")
    require(sorted(p.stem for p in (folder/"UE").glob("*.jpg"))==[f"{i:06d}" for i in range(v["frames"])],
            "UE 实机抓帧序号不完整")
    if (folder/"Compare.json").is_file():
        pair=read_json(folder/"Compare.json")
        paired=video(folder/"Compare.mp4")
        require(pair["sha256"]==receipt["sha256"] and paired["sha256"]==pair["file_sha256"] and
                paired["frames"]==pair["paired_frames"]==v["frames"] and paired["fps"]==v["fps"],
                "同步对照来源或时间轴不符")
        v["comparison"]=paired
    return v


def evaluate(a):
    result = dict(case=a.case, pending=["全片逐帧人工审看","独立接触真值"])
    tables = {}
    group = RESULTS/"UE/S1"
    torch = a.case=="torch"
    source = ROOT/"Deliveries/NightShift-03/Torch.mp4" if torch else group/f"Input/{a.view}.mp4"
    vid = result["source"] = video(source)
    if torch:
        ref,fov,info = torch_reference(vid)
    else:
        folder = group/"Reference"
        ref,fov,info,pose,tables["source_motion.csv"] = morning_reference(vid,folder/"A",a.view)
        for side in ("A", *info["side"]):
            video_file = group/f"Input/{side}.mp4"
            v = video(video_file)
            log = (folder/side/"Render.log").read_text(encoding="utf-8-sig",errors="replace")
            require(v["sha256"]==digest(folder/side/"View.mp4") and
                    v["frames"]==vid["frames"] and v["fps"]==vid["fps"], "实机和交付视频不一致")
            require("-CleanPair" in log and "-game" in log and "-MorningStart=8" in log and
                    ("-ObserverB" in log)==(side=="B") and ("-ObserverC" in log)==(side=="C") and
                    re.search(r"MORN END passed=\d+ failed=0 .*frames="+str(v["frames"])+r"\b",log),
                    "实机录制命令与完成记录不一致")
            info[f"movie{side}"]=v
        if not info["side"]:
            result["pending"].append("侧机")
        step = norm(np.diff(cols(pose,"cup_"),axis=0))*10
        info["translationIntervals"] = spans(np.r_[False,step>1e-5])
        info["translationNote"]="cup origin, excludes orientation; neither movement nor carry is contact truth"
    uv = project(ref,fov,vid["size"])
    inside = ((uv>=0)&(uv<vid["size"])).all(-1)
    info["projected"] = {s:dict(wrist=spans(inside[:,i,0]),anyTip=spans(inside[:,i,TIPS].any(-1)))
                         for i,s in enumerate(SIDES) if np.isfinite(ref[:,i]).any()}
    result["reference"]=info
    if a.capture:
        pred, state, run = read_run(named_dir(RESULTS/"Capture",a.capture),source,vid)
        result["recognition"]=run
        result["score"],tables["errors.csv"]=compare(ref,fov,pred,state,run["actorStream"],vid["size"])
        if a.runtime:
            folder=named_dir(RESULTS/"UE",a.runtime)/a.capture
            result["runtimeMovie"]=verify_runtime(folder,run,RESULTS/"Capture"/a.capture)
            played = runtime_pose(folder/"UE/poses.bin",len(pred))
            played[state==0]=np.nan
            result["exportToRuntimeMm"]=stats(norm(played-pred)*10)
            result["runtimeSha256"]=digest(folder/"UE/poses.bin")
            result["endToEnd"],tables["runtime_errors.csv"]=compare(ref,fov,played,state,run["actorStream"],vid["size"])
        else:
            result["pending"].append("独立重放骨骼回读")
        if not torch and len(pred)==len(pose):
            camera=table(group/f"Reference/{a.view}/Camera.csv",len(pred))
            result["carryTransitionErrors"]=transition_errors(pose,camera,ref,pred,state)
        if a.events:
            require(not torch, "牙缸事件仅与牙缸动静对照")
            result["events"],tables["events.csv"]=event_trace(a.events,pose,state,run,RESULTS/"Capture"/a.capture)
        elif not torch:
            result["pending"].append("自动事件")
    else:
        require(not (a.runtime or a.events), "回读或事件必须指定识别批次")
        result["pending"].append("识别结果及实机回读")
    write_report(a.save,result,tables)
    print("仅复核所选数据。待测 " + "、".join(result["pending"]))


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case",choices=["torch","morning"])
    ap.add_argument("--view",choices=["A","B","C"],default="A",help="第08场机位")
    ap.add_argument("--capture",help="Capture 下的批次名，省略时只核原片")
    ap.add_argument("--runtime",help="UE 下的实机回读批次，如 Raw01")
    ap.add_argument("--events",type=Path,help="牙缸候选事件 JSON")
    ap.add_argument("--save",help="在 Results/Object01/QA 下新建该批次，省略时只打印")
    try:
        evaluate(ap.parse_args())
    except FileNotFoundError as e:
        raise SystemExit(f"[待测] {e}")
    except (ValueError,KeyError,IndexError,OSError) as e:
        raise SystemExit(f"[异常] {e}")
