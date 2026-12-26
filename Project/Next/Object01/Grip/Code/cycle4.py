"""S4 shared-world calibration. The grip clock and game-ownership clock are separate."""
import argparse
import csv
import json

from cycle3 import (Path, np, EVENTS, VARIANTS, FIELDS, read_camera, observations, digest, put,
                    event_gate, preserve_pair, align, cup_path, variants, export, csv_out,
                    diagnostics, Incomplete, counts, smooth)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_cycle(rows, data, candidate):
    """Require the unmodified full S3 gate *and* valid paired ownership boundaries."""
    m = data["mark"]
    n = len(rows)
    if candidate.get("status") != "candidate" or candidate.get("uncertain_windows"):
        raise Incomplete("双机交互边界未确认")
    event = {name:int(candidate[name]["recommended_frame"]) for name in ("attach", "detach")}
    event.update({name:int(candidate[label]["frame"]) for name,label in [
        ("departure","departure"), ("return","return_to_support")]})
    a,up,down,b = [event[name] for name in ("attach","departure","return","detach")]
    if not 0 <= m["touch"] <= m["grip"] <= a <= up < down <= b < m["release"] <= m["withdraw"] < n:
        raise Incomplete("手指接触、道具接管、离桌、回位和真实撤手的次序冲突")
    for name,source in (("attach","attach"),("departure","departure"),("return","return_to_support"),("detach","detach")):
        start,stop = candidate[source]["frames"]
        k=event[name]
        if not start<=k<=stop or not data["has_prop"][k] or not data["direct"][k]:
            raise Incomplete("边界缺乏有效手杯观测 "+name)
    if not up <= m["lift"] < down or abs(data["delta"][down,2])>1.25:
        raise Incomplete("抬高确认或接地高度不符")
    return event


def selected(rows,d,candidate):
    # The S3 detector's confirmed clearance is retained separately. Reuse the
    # same Hermite easing with a stationary sample before the first departure.
    event=check_cycle(rows,d,candidate)
    existing=d["mark"].copy()
    motion=dict(d, mark=dict(existing,lift=event["departure"]-1,land=event["return"]))
    path,scale=cup_path(motion)
    d["mark"].update(lift=event["departure"],land=event["return"],apex=motion["mark"]["apex"])
    return event,existing,path,scale


def produce(rows,d,h,candidate,out,library,sources):
    event,existing,cup,scale=selected(rows,d,candidate)
    m=d["mark"]
    stage=align(d,h,cup)
    idx=np.arange(len(rows))
    owner=(idx>=event["attach"]) & (idx<event["detach"])
    if not stage["available"][owner].all():
        raise Incomplete("接管期间没有连续可用手部证据")
    phase=np.where(idx<m["touch"],0,np.where(idx<event["attach"],1,
                   np.where(owner,2,np.where(idx<m["withdraw"],3,4))))
    phase[~stage["available"]]=-1
    templates=[]
    for key in ("Normal","Small"):
        with np.load(library/(key+".npz"),allow_pickle=False) as params:
            templates.append(params["params"][-1])
    x,alpha=variants(d,h,cup,stage,templates)
    weight=(1.-stage["warp"])*alpha*h["valid"]
    csv_out(out/"Motion.csv",FIELDS,[
        (i,d["t"][i],i,int(stage["available"][i]),0,phase[i],stage["grip"][i],
         *cup[i],0.,0.,0.,1.) for i in idx])
    csv_out(out/"motion_events.csv",["frame","time_s","event"],
            [(i,d["t"][i],kind) for kind,i in sorted(m.items(),key=lambda x:x[1])])
    csv_out(out/"ownership.csv",["frame","time_s","attached","finger_locked","events"],[
        (i,d["t"][i],int(owner[i]),int(stage["locked"][i]),
         "|".join(key for key,f in dict(event,grip=m["grip"],raised=existing["lift"],
                                         release=m["release"],withdraw=m["withdraw"]).items() if i==f))
        for i in idx])
    csv_out(out/"evidence.csv",
            "frame hand_observation wrist_source a_weight b_weight object_source source_phase target_phase grip alignment safety free_joint_weight finger_phase".split(),
            [(i,d["source"][i],h["source"][i],*h["weights"][:,i],d["prop_src"][i],d["phase"][i],
              phase[i],stage["grip"][i],stage["warp"][i],alpha[i],weight[i],stage["phase"][i]) for i in idx])
    info=dict(status="generated",version="S4",frames=len(rows),fps=d["fps"],marks=m,source=sources,
              originalCandidates=existing,ownership=event,attachmentInterval="attach <= i < detach",
              target=dict(coordinates="UE shared world axes, cm; yaw is not subtracted from world observations",
                          scaleXYZ=scale.tolist(),supportHeight=0.,heldFingers="geometry template",upright=True),
              handEvidence=counts(d["source"]),propEvidence=counts(d["prop_src"]),wristEstimate=counts(h["source"]),
              freeAngleFrames=int((weight>0).sum()),output=int(stage["available"].sum()),
              missing=int((~stage["available"]).sum()),fingerLocked=int(stage["locked"].sum()),
              controlled=int(owner.sum()),peakCm=float(cup[:,2].max()),objectAtRestEndCm=cup[-1].tolist(),
              firstMotion=int(np.flatnonzero(np.linalg.norm(cup,axis=1)>1.e-6)[0]),
              motionHash=digest(out/"Motion.csv"),eventHash=digest(out/"motion_events.csv"),variants={})
    wrists={}
    for name,(size,origin) in VARIANTS.items():
        export(x[name],out/(name+".ahp"),fps=d["fps"],available=stage["available"])
    for name,(size,origin) in VARIANTS.items():
        wrists[name],info["variants"][name]=diagnostics(out/(name+".ahp"),out/"Checks",
            dict(stage,locked=owner),size,cup,origin,h["source"])
    free=(stage["warp"]==0.) & stage["available"]
    info["worldFreeFrames"]=int(free.sum())
    info["worldFreeDifferenceMm"]=float(max(np.linalg.norm(p[free]-wrists["Normal"][free],axis=1).max()
                                             for p in wrists.values())*10.)
    info["positionOnlyAtHoldCm"]=(wrists["Offset"][event["attach"]]-wrists["Normal"][event["attach"]]).tolist()
    put(out/"manifest.json",info)
    return info


def generate(job_a,job_b,pair,boundary,library,out):
    out.mkdir(exist_ok=False,parents=True)
    try:
        src=pair/"series.csv"
        with src.open(encoding="utf-8-sig") as f:
            rows=list(csv.DictReader(f))
        d=event_gate(rows)
        meta=load(pair/"summary.json")
        boundary_data=load(boundary)
        if meta["side"]!="R" or boundary_data["frames"]!=len(rows) or meta["artifacts"]["series.csv"]!=digest(src):
            raise Incomplete("批次或手侧不符")
        for name in ("series.csv","summary.json","rays.npz"):
            if boundary_data["source"][name]!=digest(pair/name):
                raise Incomplete("候选与识别批次不一致 "+name)
        check_cycle(rows,d,boundary_data["result"])
        # A/B extrinsics rotate any fallback observation from its own camera.
        # The already-triangulated wrist and object share the target world axes.
        d["horizontal"]=np.eye(3)
        views=[read_camera(job, meta["view_"+key],len(rows),d["fps"],float(meta["camera_"+key+"_yaw_deg"]))
               for job,key in zip((job_a,job_b),("a","b"))]
        h=observations(rows,d,views)
        sources=dict(viewHashes=[v["digest"] for v in views],pairHash=digest(src),pairedPath=str(src),
                     boundaryHash=digest(boundary),codeHash=digest(__file__),
                     s3FrozenHash=digest(Path(__file__).with_name("cycle3.py")),
                     measured=preserve_pair(pair,meta,rows,out))
        return produce(rows,d,h,boundary_data["result"],out,library,sources)
    except (ValueError,KeyError,OSError) as error:
        rejected=dict(status="rejected",reason=str(error))
        put(out/"rejected.json",rejected)
        return rejected


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ("job_a","job_b","pair","boundary","library","out"):
        parser.add_argument(field,type=Path)
    result=generate(**vars(parser.parse_args()))
    print(json.dumps({k:v for k,v in result.items() if k!="variants"},ensure_ascii=False,indent=2))
    raise SystemExit(0 if result["status"]=="generated" else 3)
