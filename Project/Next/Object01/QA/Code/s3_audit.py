"""Post-freeze S3 scorer. Never emits source timings on stdout. Run only after independent handoff."""
import argparse
import csv
from pathlib import Path
import re
import subprocess

from qa_common import (ROOT, RESULTS, PROJECT, FLIP, TIPS, Rotation, ahp, cols, matrices, named_dir, norm,
                       np, read_json, require, runtime_pose, stats, table, video, write_report)
from s1 import read_run, verify_runtime
from s2 import geometry, skin_map
from s3_origin import (QA, UE, SRC, REF, normal_file, sign, pose_rows, verify_origin,
                       verify_v2, signatures)
from s3_metrics import compare_position, controls, displacement, one_to_one, points, support, tracking

VIEWS=("A","B")
CASES=("Normal","Small","Offset","Both")
N=170
FPS=30.


def read_rows(path):
    with normal_file(path).open(encoding="utf-8-sig",newline="") as f:
        a=list(csv.DictReader(f,strict=True))
    require(a and all(None not in row and int(row["frame"])==i for i,row in enumerate(a)),"非连续帧序")
    return a


def gate_point_errors(actual,predicted,eligible):
    err=norm(actual-predicted)*10
    return dict(expected=int(eligible.sum()), stats=stats(np.where(eligible,err,np.nan)))


def flags(values):
    require(np.isin(values,(0,1)).all(),"状态不是 0/1")
    return values.astype(bool)


def event_rows(runtime):
    """Observe support and attachment separately. Do not emit any skin-contact truth."""
    held=flags(runtime["attached"])
    cup=cols(runtime,"c")
    up=matrices(cols(runtime,"cq","xyzw"))[:,:,2]
    clear=(cup[:,2]+.005-3.8*norm(up[:,:2]))*10
    airborne=clear>1.
    events=[]
    for state,begin,end in ((held,"grip","release"),(airborne,"lift","land")):
        for i in np.flatnonzero(np.diff(state))+1:
            events.append((int(i),"R","cup",begin if state[i] else end))
    return events


def predictions(rows):
    mapping={"stable_grip_candidate":"grip","hold_after_gap":"grip","hold_at_first_observation":"grip",
             "lift_candidate":"lift","set_down_candidate":"land","release_candidate":"release"}
    return [(i,"R","cup",mapping[k]) for i,row in enumerate(rows)
            for k in row["events"].split("|") if k in mapping]


def check_input_paths(summary):
    # An allowed path can be followed only if its parent resolves to this project's input folders.
    cmd=summary["command"]
    require(isinstance(cmd,list) and len(cmd)>=8,"需要完整双机命令")
    resolved=[(ROOT/Path(s)).resolve() for s in cmd[1:8]]
    cap=RESULTS/"Capture"
    for i,letter in enumerate(VIEWS):
        job,track,camera=resolved[3*i:3*i+3]
        require(job==cap/f"S3-{letter}2" and track==cap/"S3-Rim02"/letter and
                camera==cap/f"S3-Cal02/{letter}.csv" and sign(camera)==sign(SRC/f"Auxiliary/v2/{letter}.csv"),
                "双机未使用独立冻结的标定和新识别")
        meta=summary["view_"+letter.lower()]
        files=[job/"input.mp4",track/"track.csv",camera]
        require(all(sign(p)==meta[p.name] for p in files),"单机视频、跟踪或相机签名错误")
        require(read_json(normal_file(track/"track.json"))["sha256"]==meta["input.mp4"],"道具跟踪输入不符")
        if not i:
            require(sign(track.parent/"circle.csv")==summary["circle_sha256"],"杯口轨迹未绑定")
    return resolved


def score_capture(pair,tables):
    summary=read_json(normal_file(pair/"summary.json"))
    verification=read_json(normal_file(pair/"verification.json"))
    require(verification["summary_sha256"]==sign(pair/"summary.json"),"冻结摘要已变化")
    calibration=RESULTS/"Capture/S3-Cal02/cameras.json"
    require(sign(calibration)==verification["calibration_sha256"]==sign(SRC/"Auxiliary/v2/cameras.json"),
            "标定来源未绑定")
    modules=PROJECT/"Capture/Code"
    require(all(sign(modules/k)==summary["algorithms"][k] for k in ("cycle.py","events.py","pair.py","s3_pair.py"))
            and sign(modules/"rim.py")==verification["rim"]["algorithm"],"冻结后识别实现变化")
    require((summary["frames"],summary["fps"],summary["side"])==(N,FPS,"R"),"双机帧数或手侧错误")
    paths=check_input_paths(summary)
    require(paths[-1]==pair,"运行输出与双机命令不符")
    for name in ("rays.npz","series.csv"):
        require(sign(pair/name)==summary["artifacts"][name],"双机产物已变化")
    data=table(pair/"series.csv",N)
    require(np.allclose(data["time_s"],np.arange(N)/FPS,atol=1e-6,rtol=0),"双机时间轴异常")
    rows=read_rows(pair/"series.csv")
    original=table(REF/"A/runtime.csv",N)
    bones=pose_rows(REF/"A",N).reshape(N,2,33,7)
    truth=points(bones[...,:3],matrices(bones[...,3:]))
    calibrated=read_json(SRC/"Auxiliary/v2/cameras.json")["cameras"]
    scores=dict(manualRoi=True,inputs=signatures([pair/"verification.json",pair/"summary.json",
                  pair/"series.csv",pair/"rays.npz",calibration,paths[1].parent/"circle.csv"]))
    masks=[]
    ahps=[]
    for j,letter in enumerate(VIEWS):
        cam=calibrated[letter]
        movie=SRC/f"Input/{letter}.mp4"
        out,state,info=read_run(paths[3*j],movie,video(movie))
        require(sign(paths[3*j]/"check.json")==verification[letter]["check_sha256"],"单机核对记录变化")
        require(abs(info["actorStream"]["hfov"]-cam["hfov"])<.001,"有效视角不符")
        require(info["sha256"]["Hands.npz"]==summary["view_"+letter.lower()]["Hands.npz"],
                "手状态不属于该识别批次")
        require(np.array_equal(state[:,1]==2,flags(data["direct_"+letter.lower()])),"直接检出计数不同")
        ahps.append(info["sha256"]["Performance.ahp"])
        xyz=(truth-np.array(cam["position"]))@Rotation.from_quat(cam["xyzw"]).as_matrix()
        ref=xyz[...,[1,2,0]]*FLIP
        uv=ref@np.asarray(cam["K"]).T
        uv=uv[:,:,:2]/np.where(uv[:,:,2:]>0,uv[:,:,2:],np.nan)
        inside=((uv>=0)&(uv<[1920,1440])).all(-1)
        masks.append(inside)
        scores[letter]=dict(ingress=info,metrics=tracking(ref,out[:,1],inside,state[:,1]))
        raw=UE/"S3Raw"/f"S3-{letter}2"
        if (raw/"Verified.json").is_file():
            verify=verify_runtime(raw,info,paths[3*j])
            played=runtime_pose(raw/"UE/poses.bin",N)
            played[state==0]=np.nan
            scores[letter]["rawUE"]=dict(video=verify,transferMm=stats(norm(played-out)*10),
                        endToEnd=tracking(ref,played[:,1],inside,state[:,1]),poses=sign(raw/"UE/poses.bin"))
    with np.load(pair/"rays.npz",allow_pickle=False) as z:
        require(np.allclose(z["time"],np.arange(N)/FPS,atol=1e-6,rtol=0),"双机交会时钟错误")
        joints=z["joints_cm"]
        mask=np.isfinite(joints).all(-1)
        require(joints.shape==truth.shape and np.array_equal(mask.sum(1),data["paired_joints"]),
                "交会关节掩码异常")
        common=masks[0]&masks[1]
        scores["stereo"]=tracking(truth,joints,common,np.where(mask[:,0],2,0))
        scores["filteredWrist"]=gate_point_errors(truth[:,0],z["filtered_wrist_cm"],common[:,0])
        require(summary.get("reference","").startswith("cup rim centre"),"物体参考点未能确认")
        rim=cols(original,"c")+10.6*matrices(cols(original,"cq","xyzw"))[:,:,2]
        expected=np.ones(N,bool)
        scores["object"]={k:dict(absoluteMm=gate_point_errors(rim,z[k],expected)["stats"],
                        displacementFromF0Mm=displacement(rim,z[k],expected))
                        for k in ("object_cm","filtered_object_cm")}
        def difference(i,k):
            p=z[k][i]-rim[i]
            d=p-(z[k][0]-rim[0])
            return norm(p)*10,norm(d)*10
        traces=[]
        for i in range(N):
            raw_abs,raw_delta=difference(i,"object_cm")
            fil_abs,fil_delta=difference(i,"filtered_object_cm")
            tip_dist=norm((joints[i,list(TIPS)]-joints[i,0])-(truth[i,list(TIPS)]-truth[i,0]))*10
            traces.append(dict(frame=i,rawRimMm=raw_abs,rawDeltaMm=raw_delta,filteredRimMm=fil_abs,
                filteredDeltaMm=fil_delta,stereoWristMm=norm(joints[i,0]-truth[i,0])*10,
                filteredWristMm=norm(z["filtered_wrist_cm"][i]-truth[i,0])*10,
                tipHits=int((tip_dist<20).sum()),solvedTips=int(np.isfinite(tip_dist).sum())))
        tables["tracking.csv"]=traces
        held=flags(original["attached"])
        scores["holdCoverageProxy"]=dict(expected=int(held.sum()),
            wristOrObjectMissing=int((held&(~np.isfinite(z["filtered_object_cm"]).all(1)|
                                            ~np.isfinite(z["filtered_wrist_cm"]).all(1))).sum()),
            note="程序持握窗口覆盖率，不是独立指腹接触标注")
    refs=event_rows(original)
    pred=predictions(rows)
    scores["eventsVsProgramOnly"]=one_to_one(refs,pred,FPS)
    scores["supportEventsOnly"]=one_to_one([x for x in refs if x[-1] in ("lift","land")],
                                          [x for x in pred if x[-1] in ("lift","land")],FPS)
    scores["programReference"]=refs
    scores["inferredEvents"]=pred
    scores["contactF1"]=None
    scores["notVerified"]="运行时文件访问、独立触碰标签、手经过和触而不拿仍需另核"
    return scores,ahps


def editable_checks(folder,ahps):
    edit=folder.parent/"Edit-S3"
    index=read_json(normal_file(edit/"manifest.json"))
    report={}
    for name in (*CASES,"OriginalA","OriginalB"):
        info=index[name]
        require(info["blend"]==sign(edit/(name+".blend")) and info["checks"]["frames"]==N and
                info["checks"]["fps"]==FPS and info["checks"]["bones"]==66,"编辑文件或重载摘要不符")
        if name in CASES:
            require(info["ahp"]==sign(folder/(name+".ahp")) and info["motion"]==sign(folder/"Motion.csv") and
                    info["evidence"]==sign(folder/"evidence.csv"),"适配编辑工程来源不符")
        else:
            require(info["inputSHA256"]==ahps["AB".index(name[-1])],"原始编辑工程来源不符")
        report[name]=dict(blend=info["blend"],reportedPeakMm=info["checks"]["peakMm"])
    return report


def grip_inputs(pair,ahps,folder):
    meta=read_json(normal_file(folder/"manifest.json"))
    require(sign(PROJECT/"Grip/Code/cycle3.py")==meta["source"]["codeHash"],"生成程序与冻结版本不同")
    require(meta["status"]=="generated" and meta["frames"]==N and meta["fps"]==FPS and
            meta["source"]["viewHashes"]==ahps and meta["source"]["pairHash"]==sign(pair/"series.csv"),
            "握姿不是该批双机录入")
    m=table(folder/"Motion.csv",N)
    require(np.array_equal(m["sensor_frame"],np.arange(N)) and np.allclose(m["time_s"],np.arange(N)/FPS,
            atol=1.e-6,rtol=0),"动作帧与源证据未逐一对应")
    flags(m["valid"])
    matrices(cols(m,"q","xyzw"))
    require(np.isfinite(cols(m,"d")).all() and np.all((m["grip"]>=0)&(m["grip"]<=1)),"道具轨迹或握持值不合法")
    streams={}
    for name in CASES:
        p,r,h=ahp(normal_file(folder/(name+".ahp")))
        require(h["frames"]==N and abs(h["fps"]-FPS)<.0001 and
                h["sha256"]==meta["variants"][name]["sha256"],"动作流规格或签名错误")
        streams[name]=(p[:,0],r[:,0])
    inputs=[folder/f for f in ("manifest.json","motion_events.csv","Motion.csv","evidence.csv")]
    e=table(folder/"evidence.csv",N)
    require(np.array_equal(e["target_phase"],m["phase"]) and np.allclose(e["grip"],m["grip"]),
            "适配阶段或握力不符")
    return m,streams,dict(sources=signatures(inputs),variants={k:sign(folder/(k+".ahp")) for k in CASES},
                          heldFrames=int((m["phase"]==2).sum()),freeAngleFrames=int((e["free_joint_weight"]>0).sum()),
                          maxHeldFreeWeight=float(e["free_joint_weight"][m["phase"]==2].max(initial=0)))


def audit_game(folder,case,motion,streams,bind):
    require(case in (*CASES,"Play","Play2") and folder==UE/("S3-"+case),"未登记的实机批次")
    interactive=case in ("Play","Play2")
    log=normal_file(folder/"Render.log").read_text(encoding="utf-8-sig",errors="replace")
    if "LogExit: Exiting." not in log:
        raise FileNotFoundError("实机未结束")
    frozen=read_json(normal_file(folder/"input.json"))
    names=[k+".ahp" for k in CASES]+["Motion.csv","motion_events.csv"]
    hashes={str(Path(r["Path"]).resolve()):r["Hash"].lower() for r in frozen}
    target_folder=RESULTS/"Grip/S3"
    require(len(frozen)==len(names) and hashes=={str(target_folder/k):sign(target_folder/k) for k in names},
            "实机输入与冻结批次不符")
    require(all("O1 clip "+(target_folder/f).as_posix()+" " in log.replace("\\","/") for f in names[:4]),
            "实机未使用指定的四份手部流")
    require(all(s in log for s in ("-game","S3 READY","S3 DONE","LogExit: Exiting.")) and
            ": Error:" not in log and ("-S3Replay" in log)!=interactive,"缺运行记录或模式异常")
    media=video(normal_file(folder/"UE.mp4"))
    n=media["frames"]
    require(media["fps"]==FPS and (interactive or n==N),"游戏录像未覆盖完整时钟")
    raw=table(folder/"runtime.csv",n)
    ctrl=table(folder/"control.csv",n)
    frames=np.atleast_2d(np.loadtxt(normal_file(folder/"frames.csv"),delimiter=","))
    require(len(frames)==n and np.array_equal(frames[:,0],np.arange(n)) and
            np.all(frames[:,2:4]==media["size"]) and np.max(abs(frames[:,5:7]))<.0001,
            "逐帧抓图与相机回读不同步")
    idx=ctrl["source_frame"].astype(int)
    require(np.array_equal(idx,ctrl["source_frame"]) and np.all((idx>=0)&(idx<N)) and
            np.array_equal(raw["sensor"],idx) and np.allclose(raw["clock_s"],np.arange(n)/FPS,
            rtol=0,atol=1e-5),"源帧映射错误")
    take=ctrl["take"].astype(int)
    require(np.isin(take,range(4)).all() and np.array_equal(take,ctrl["take"]) and
            np.array_equal(take%2,raw["slot"]),"档位不符")
    if not interactive:
        require(np.all(take==CASES.index(case)) and np.array_equal(idx,np.arange(N)),"原时钟回放错位")
    valid=flags(raw["valid"])
    held=flags(raw["attached"])
    require(np.array_equal(valid,flags(motion["valid"][idx])) and np.array_equal(held,flags(ctrl["active"]))
            and np.array_equal(ctrl["phase"],motion["phase"][idx]) and np.array_equal(raw["phase"],ctrl["phase"]),
            "游戏状态与源动作不一致")
    bones=pose_rows(folder,n)
    require(sign(folder/"bones.txt")==sign(REF/"A/bones.txt"),"实机骨序不同")
    cup=cols(raw,"c")
    wrist=cols(raw,"w")
    cr=matrices(cols(raw,"cq","xyzw"))
    require(np.max(norm(bones[:,0,:3]-wrist))<=.001,"腕部坐标系不符")
    local=(bones[:,:33,:3]-cup[:,None])@cr
    lr=cr.transpose(0,2,1)[:,None]@matrices(bones[:,:33,3:])
    scale=np.where(take%2==0,1.,.8)
    report=dict(movie=media,inputsVerified=True,physical=support(cup,cr,held,valid,3.8*scale),
                attachmentDeltaMm=stats(raw["attach_delta_mm"]),
                heldVsPhaseDisagreement=int(np.sum(held!=(raw["phase"]==2))),
                files=signatures([folder/k for k in ("runtime.csv","control.csv","frames.csv","UE-pose.bin","Render.log")]))
    if interactive:
        report["controlTrace"]=controls(read_rows(folder/"control.csv"))
        report["manual"]="真实按键交 BE 专项，Play 不并入原片时钟"
        return report,None,[]
    target=cols(motion,"d")+([3.5,5,0] if case in ("Offset","Both") else [0,0,0])
    report["cupTargetErrorMm"]=stats(norm(cup-target)*10)
    expected_p,expected_r=streams[case]
    delta=norm(local-expected_p)*10
    delta[~valid]=np.nan
    report["transferMm"]=stats(delta)
    qdiff=(lr@expected_r.transpose(0,1,3,2)).reshape(-1,3,3)
    angles=np.degrees(Rotation.from_matrix(qdiff).magnitude()).reshape(n,33)
    angles[~valid]=np.nan
    report["transferDeg"]=stats(angles)
    report["motionVsSupportReference"]=event_rows(raw)
    if case=="Normal":
        old=table(REF/"A/runtime.csv",N)
        orig=pose_rows(REF/"A",N).reshape(N,2,33,7)
        actual=pose_rows(folder,n).reshape(N,2,33,7)
        ref_hand=points(orig[...,:3],matrices(orig[...,3:]))
        new_hand=points(actual[...,:3],matrices(actual[...,3:]))
        report["derivedNotTracking"]=dict(
            wristWorldMm=stats(norm(new_hand[:,0]-ref_hand[:,0])*10),
            tipWristRelativeMm=stats(norm((new_hand[:,TIPS]-new_hand[:,:1])-(ref_hand[:,TIPS]-ref_hand[:,:1]))*10),
            bottomOriginWorldMm=stats(norm(cup-cols(old,"c"))*10))
    report["geometry"],trace=geometry(local,lr,valid,held,float(scale[0]),bind)
    return report,dict(cup=cup,wrist=wrist,held=held,valid=valid,source=idx,eye=cols(raw,"eye_")),trace


def execute(args):
    require(re.fullmatch("S3[A-Za-z0-9_-]+",args.save) and args.pair.startswith("S3"),"只能指定 S3 批次")
    pair=named_dir(RESULTS/"Capture",args.pair)
    report={"stage":"冻结后独立复核，不自动裁定","cases":{},"pending":[],"errors":[]}
    tables={}
    def attempt(key,fn):
        try:
            return fn()
        except FileNotFoundError:
            report["pending"].append(key)
        except (ValueError,IndexError,KeyError,TypeError,OSError,RuntimeError,csv.Error,subprocess.SubprocessError) as exc:
            report["errors"].append(dict(check=key,error=str(exc)[:160]))
        return None
    report["provenance"]=attempt("来源",lambda:verify_origin(QA/"S3Origin01"))
    report["projection"]=attempt("标定",verify_v2)
    if report["provenance"] and report["projection"]:
        solved=attempt("A2、B2、双机",lambda:score_capture(pair,tables))
        if solved:
            report["capture"],hashes=solved
            report["editable"]=attempt("编辑文件签名",lambda:editable_checks(RESULTS/"Grip/S3",hashes))
            for v in "AB":
                if "rawUE" not in report["capture"][v]:
                    report["pending"].append("原始回读 "+v)
            grip=attempt("握姿输入",lambda:grip_inputs(pair,hashes,RESULTS/"Grip/S3"))
            if grip:
                motion,streams,report["grip"]=grip
                bind=skin_map()
                cases={}
                for case in (*CASES,*(("Play","Play2") if args.controls else ())):
                    item=attempt(case,lambda:audit_game(UE/("S3-"+case),case,motion,streams,bind))
                    if item:
                        report["cases"][case],cases[case],tables[case+".csv"]=item
                for a,b in (("Normal","Offset"),("Small","Both")):
                    if a in cases and b in cases:
                        report[a+"Vs"+b]=attempt(a+"Vs"+b,lambda:compare_position(cases[a],cases[b],[3.5,5,0]))
    report["pending"]+=["BE 真实输入","负例与异常注入独立结果","全网格和同步实机人工复看","剧情成品"]
    write_report(args.save,report,tables)
    return 1 if report["errors"] else 3 if report["pending"] else 0


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen",action="store_true",required=True,help="仅两组冻结且获正式复核派单后使用")
    parser.add_argument("--pair",required=True,help="Capture 下冻结的双机批次名")
    parser.add_argument("--controls",action="store_true",help="同时读取首版 Play 和复验版 Play2，均不参与四档评分")
    parser.add_argument("--save",required=True,help="QA 下 S3 开头且不存在的结果目录")
    raise SystemExit(execute(parser.parse_args()))
