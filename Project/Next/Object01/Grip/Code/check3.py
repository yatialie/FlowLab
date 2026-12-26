"""Audit replayed S3 target output. No source animation or reference labels."""
import argparse
import csv
import json
from cycle3 import Path, R, np, digest, put, unpack, VARIANTS
from replay_check import check, peak, angles
from model import PLANE


def table(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def xyz(rows,keys):
    return np.array([[float(r[key]) for key in keys] for r in rows])


def temporal(pos,rotation,valid,release,fps):
    """First/second differences across adjacent *usable* frames only."""
    v=np.diff(pos[:,0],axis=0)*10.
    a=np.diff(v,axis=0)
    rot=rotation[:,:17]
    dr=R.from_matrix((rot[1:]@rot[:-1].swapaxes(-2,-1)).reshape(-1,3,3)).as_rotvec()
    dr=np.rad2deg(dr.reshape(len(v),17,3))
    ddr=np.diff(dr,axis=0)
    summary={}
    for name,mask in (("full",valid),("withdraw",valid & (np.arange(len(valid))>=release-1))):
        adjacent=mask[1:] & mask[:-1]
        triples=adjacent[1:] & adjacent[:-1]
        pairs=np.flatnonzero(adjacent)+1
        mid=np.flatnonzero(triples)+2
        vel=np.linalg.norm(v[adjacent],axis=1)
        acc=np.linalg.norm(a[triples],axis=1)
        delta=np.linalg.norm(dr[adjacent],axis=2).max(1)
        turn=np.linalg.norm(ddr[triples],axis=2).max(1)
        summary[name]=dict(wristStepMm=peak(vel,pairs),wrist2ndDiffMm=peak(acc,mid),
                           speedMps=peak(vel*.001*fps,pairs),accelMps2=peak(acc*.001*fps**2,mid),
                           angularStepDeg=peak(delta,pairs),angular2ndDiffDeg=peak(turn,mid))
    return summary


def audit(clips, replay_root, output):
    info=json.loads((clips/"manifest.json").read_text(encoding="utf8"))
    accepted=info["marks"]
    motion=table(clips/"Motion.csv")
    evidence=table(clips/"evidence.csv")
    ids=np.arange(len(motion))
    prop=xyz(motion,["dx","dy","dz"])
    phase=xyz(motion,["phase"])[:,0]
    available=xyz(motion,["valid"])[:,0].astype(bool)
    alignment=xyz(evidence,["alignment"])[:,0]
    active=(phase==2)&available
    free=(alignment<1.e-6)&available
    grounded=(ids>=accepted["land"]) | (ids<accepted["lift"])
    output.mkdir(exist_ok=False,parents=True)
    result=dict(tracks={},motionSha=digest(clips/"Motion.csv"),
                sourceManifest=digest(clips/"manifest.json"),frames=len(ids),
                contactFrames=int(active.sum()),freeFrames=int(free.sum()))
    wrist={}
    for name,(scale,offset) in VARIANTS.items():
        folder=replay_root/("S3-"+name)
        rows=table(folder/"runtime.csv")
        expected=clips/(name+".ahp")
        if digest(expected)!=info["variants"][name]["sha256"]:
            raise RuntimeError("Clip changed")
        p,q,rate,_=unpack(expected)
        # Read a separate game process's output; indices must match the
        # source file and must not have been retimed or trimmed at the ends.
        if len(rows)!=len(ids) or not np.array_equal(xyz(rows,["frame"])[:,0],ids):
            raise RuntimeError("Expected full-rate evidence from independent target UE")
        if not np.allclose(xyz(rows,["clock_s"])[:,0],ids/rate,atol=.0001):
            raise RuntimeError("Misaligned clock")
        tc=xyz(rows,["cx","cy","cz"])
        tq=R.from_quat(xyz(rows,["cqx","cqy","cqz","cqw"])).as_matrix()
        hold=xyz(rows,["attached"])[:,0].astype(bool)
        data=np.fromfile(folder/"UE-pose.bin",dtype=np.dtype([("frame","<i4"),("bones","<f4",(66,7))]))
        if not np.array_equal(data["frame"],ids):
            raise RuntimeError("Bone clock mismatch")
        transforms=data["bones"].astype(float)
        pos=(transforms[:,:,:3]-tc[:,None])@tq
        bases=R.from_quat(transforms[:,:,3:].reshape(-1,4)).as_matrix().reshape(len(ids),66,3,3)
        ori=tq[:,None].swapaxes(-2,-1)@bases@PLANE
        error=np.linalg.norm((pos-p)[available,:33],axis=-1).max(axis=1)*10.
        geodesic=angles((ori@q.swapaxes(-1,-2))[available,:33]).max(axis=1)
        wrist[name]=transforms[:,0,:3]
        terms=check(folder,output/name)
        picked=[v for k,v in terms.items() if k in ("Normal","Small")]
        if len(picked)!=1:
            raise RuntimeError("A target recording must use one mesh")
        geom=picked[0]
        bottom=tc[:,2]-3.8*scale*np.linalg.norm(tq[:,2,:2],axis=1)
        early=ids<accepted["lift"]
        released=ids>=accepted["release"]
        result["tracks"][name]=dict(
            skeleton=digest(expected),cameraWorld=terms["inputs"],targetCm=offset,
            dynamics=temporal(transforms[:,:,:3],bases,available,accepted["release"],rate),
            outputPoseMm=peak(error,ids[available]),outputOrientationDeg=peak(geodesic,ids[available]),
            propErrorMm=peak(np.linalg.norm(tc-prop-offset,axis=1)*10.,ids),
            attachmentMismatch=int((hold!=active).sum()),
            attachStepMm=float(np.linalg.norm(pos[accepted["grip"],0]-pos[accepted["grip"]-1,0])*10.),
            detachStepMm=float(np.linalg.norm(pos[accepted["release"],0]-pos[accepted["release"]-1,0])*10.),
            prematureMotionMm=float(np.linalg.norm(tc[early]-tc[0],axis=1).max()*10.),
            onTablePeakMm=float(abs(bottom[grounded]).max()*10.),
            finalHeightMm=float(bottom[-1]*10.),
            afterReleaseMotionMm=float(np.linalg.norm(tc[released]-tc[-1],axis=1).max()*10.),
            minimumTableMm=geom["patches"]["handTable"]["minMm"],
            holdDriftMm=max((s["driftMm"]["value"] for s in geom["stability"]),default=None),
            wristStep=geom["step"],tipAndBack=geom["patches"],
            minWallBoundMm=min(geom[k]["wall_bound_mm"]["min"] for k in ("hold","transition")),
            minHandleBoundMm=min(geom[k]["handle_bound_mm"]["min"] for k in ("hold","transition")),
            selfContactFrames=sum(geom[k]["selfIntersectFrames"] for k in ("hold","transition")))
    for name,(_,offset) in VARIANTS.items():
        base=wrist["Normal"] if name in ("Normal","Offset") else wrist["Small"]
        err=np.linalg.norm(wrist[name][free]-wrist["Normal"][free],axis=1)
        result["tracks"][name]["freeWorldPeakMm"]=float(err.max()*10.)
        result["tracks"][name]["heldPlacementErrorMm"]=float(
            np.linalg.norm((wrist[name]-base-offset)[active],axis=1).max()*10.)
    put(output/"summary.json",result)
    print(json.dumps({k:{f:v for f,v in stats.items() if not isinstance(v,(list,dict,str))}
                      for k,stats in result["tracks"].items()},indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for item in ["clips","replay_root","output"]:
        parser.add_argument(item,type=Path)
    audit(**vars(parser.parse_args()))
