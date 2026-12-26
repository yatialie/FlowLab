"""Audit independent S4 full-clock target recordings, never the capture side."""
import argparse
from cycle4 import Path, np, VARIANTS, load, digest, put
from check3 import R, temporal, peak, xyz, table
from inspect_grip import unpack, ahp
from replay_check import check, angles


def audit(clips, targets, out, variants):
    info=load(clips/"manifest.json")
    assert info["version"]=="S4" and info["motionHash"]==digest(clips/"Motion.csv")
    motion=table(clips/"Motion.csv")
    event=info["ownership"]
    ids=np.arange(len(motion))
    held=(ids>=event["attach"]) & (ids<event["detach"])
    grounded=(ids<event["departure"]) | (ids>=event["return"])
    shaping=table(clips/"evidence.csv")
    free=xyz(shaping,["alignment"])[:,0]==0.
    out.mkdir(parents=True,exist_ok=False)
    wrists={}
    result=dict(input=digest(clips/"manifest.json"), variants={})
    for name in variants:
        scale,origin=VARIANTS[name]
        src=targets/("S4-"+name)
        rows=table(src/"runtime.csv")
        assert len(rows)==len(ids) and np.array_equal(xyz(rows,["sensor"])[:,0],ids)
        assert np.array_equal(xyz(rows,["phase"]),xyz(motion,["phase"]))
        assert np.array_equal(xyz(rows,["attached"])[:,0],held)
        raw=clips/(name+".ahp")
        assert info["variants"][name]["sha256"]==digest(raw)
        p,q,fps,_=unpack(raw)
        with np.errstate(invalid="raise"):
            srcp=np.fromfile(src/"UE-pose.bin",dtype=np.dtype([("frame","<i4"),("bones","<f4",(66,7))]))
            assert np.array_equal(srcp["frame"],ids)
            actual=srcp["bones"].astype(float)
            basis=R.from_quat(actual[:,:,3:].reshape(-1,4)).as_matrix().reshape(len(ids),66,3,3)
            expected=xyz(motion,["dx","dy","dz"])+origin
            cup=xyz(rows,["cx","cy","cz"])
            diff=np.linalg.norm(actual[:,:,:3]-expected[:,None]-p,axis=-1)*10.
        records=check(src,out/name)
        geo=records["Normal" if scale==1. else "Small"]
        error=angles((basis@ahp.Y)@q.swapaxes(-2,-1))
        wrists[name]=actual[:,0,:3]
        before=ids<event["departure"]
        after=ids>=event["return"]
        dynamics=temporal(actual[:,:,:3],basis,np.ones(len(ids),bool),info["marks"]["release"],fps)
        result["variants"][name]=dict(
            files=records["inputs"],frames=len(ids),dynamics=dynamics,
            relativeHoldDriftMm=max(s["driftMm"]["value"] for s in geo["stability"]),
            posePeakMm=peak(diff[:,:33].max(1),ids),anglePeakDeg=peak(error[:,:33].max(1),ids),
            cupPeakMm=peak(np.linalg.norm(cup-expected,axis=1)*10.,ids),
            heightAtRestMm=float(abs(cup[grounded,2]).max()*10.),
            prematureMm=float(np.ptp(cup[before],axis=0).max()*10.),
            afterReleaseMm=float(np.ptp(cup[after],axis=0).max()*10.),
            selfCollisionFrames=geo["hold"]["selfIntersectFrames"]+geo["transition"]["selfIntersectFrames"],
            minimumWallBoundMm=min(geo[s]["wall_bound_mm"]["min"] for s in ("hold","transition")),
            minimumHandleBoundMm=min(geo[s]["handle_bound_mm"]["min"] for s in ("hold","transition")),
            minimumHandToTableMm=geo["patches"]["handTable"]["minMm"])
    if "Normal" in wrists:
        for name,v in wrists.items():
            result["variants"][name]["freeWorldDifferenceMm"]=float(np.linalg.norm(
                (v-wrists["Normal"])[free],axis=1).max()*10.)
    put(out/"summary.json",result)
    for name,row in result["variants"].items():
        print(name,"world mm",row["posePeakMm"],"wrist",row["dynamics"]["withdraw"]["wristStepMm"],
              "second",row["dynamics"]["withdraw"]["wrist2ndDiffMm"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("clips","targets","out"):
        parser.add_argument(arg,type=Path)
    parser.add_argument("--variants",nargs="+",choices=tuple(VARIANTS),default=list(VARIANTS))
    audit(**vars(parser.parse_args()))
