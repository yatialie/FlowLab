"""Attribute the delivered wrist step to observed motion, reach alignment and collision attenuation.

Reconstruct only from frozen video estimates and target hand/prop templates. Never use reference UE shots.
"""
import argparse
from cycle4 import Path, np, VARIANTS, load, digest, event_gate, read_camera, observations, put
from cycle3 import animate, pose_curve, csv_out, unpack
from check3 import temporal, table, xyz


def length(v):
    return np.linalg.norm(v, axis=-1)


def audit(job_a,job_b,pair,clips,library,out):
    out.mkdir(exist_ok=False,parents=True)
    meta=load(pair/"summary.json")
    manifest=load(clips/"manifest.json")
    assert manifest["version"]=="S4" and manifest["source"]["pairHash"]==digest(pair/"series.csv")
    rows=table(pair/"series.csv")
    d=event_gate(rows)
    d["horizontal"]=np.eye(3)
    views=[read_camera(root,meta["view_"+key],len(rows),d["fps"],meta["camera_"+key+"_yaw_deg"])
           for root,key in zip((job_a,job_b),("a","b"))]
    assert [v["digest"] for v in views]==manifest["source"]["viewHashes"]
    h=observations(rows,d,views)
    if not h["xyz"].all():
        raise ValueError("Raw step attribution requires uninterrupted paired wrist positions")
    with np.load(pair/"rays.npz") as src:
        raw=src["joints_cm"][:,0].copy()
    if not np.isfinite(raw).all():
        raise ValueError("Cannot compare a missing source sample")
    paired=xyz(rows,["wrist_x_cm","wrist_y_cm","wrist_z_cm"])
    e=table(clips/"evidence.csv")
    aligned=xyz(e,["alignment"])
    attenuation=xyz(e,["safety"])
    motion=xyz(table(clips/"Motion.csv"),["dx","dy","dz"])
    with np.load(library/"Normal.npz") as pack:
        opening=animate(pack["params"][-1])[0,:3]
    extent=np.array([25.,18.,12.])
    free=opening+extent*np.tanh(h["world"]/extent)
    free[:,2]=np.maximum(free[:,2],5.6)
    report={"sourceHash":digest(pair/"series.csv"),"transferHash":digest(clips/"manifest.json"),"variants":{}}
    release=manifest["marks"]["release"]
    at=np.arange(1,len(rows))
    def difference(array):
        return np.diff(array,axis=0)*10.
    def mean(array):
        return .5*(array[1:]+array[:-1])
    def metric(seq):
        j=int(np.argmax(seq[release-1:]))+release-1
        return dict(peak=float(seq[j]),frame=j+1)
    reference={"triangulated":raw,"captureFiltered":paired,"gripFiltered":h["world"],"limitedFree":free}
    for tag,(scale,offset) in VARIANTS.items():
        blob=clips/(tag+".ahp")
        assert digest(blob)==manifest["variants"][tag]["sha256"]
        p,q,fps,_=unpack(blob)
        world=p+motion[:,None,:]+offset
        with np.load(library/("Normal.npz" if scale==1. else "Small.npz")) as pack:
            target=pose_curve(pack["params"][-1],xyz(e,["grip"])[:,0])[:,:3]+motion+offset
        no_limit=(1.-aligned)*free+aligned*target
        actual=world[:,0]
        advance=difference(actual)
        pure_source=(1.-mean(aligned))*difference(free)
        pure_target=mean(aligned)*difference(target)
        switch=np.diff(aligned,axis=0)*(mean(target)-mean(free))*10.
        safety=difference(actual-no_limit)
        components={"videoFree":pure_source,"targetCurve":pure_target,"reachBlend":switch,"clearanceCorrection":safety}
        assert np.allclose(sum(components.values()),advance,atol=1.e-5)
        # Positive values add forward motion, negative oppose it. Projections
        # (unlike distances) sum to the observed displacement magnitude.
        forward=advance/np.maximum(length(advance)[:,None],1.e-9)
        contributions={key:(v*forward).sum(1) for key,v in components.items()}
        series={k:length(difference(v)) for k,v in dict(reference,withoutSafety=no_limit,actual=actual).items()}
        j=metric(series["actual"])["frame"]-1
        fields={"frame":at,**series,**contributions,"safety_from":attenuation[:-1,0],
                "safety_to":attenuation[1:,0],"alignment_from":aligned[:-1,0],"alignment_to":aligned[1:,0]}
        csv_out(out/(tag+".csv"),fields.keys(),zip(*fields.values()))
        report["variants"][tag]=dict(
            peakWithdrawFrame=j+1, maxStepsMm={k:metric(v) for k,v in series.items()},
            stepAtPeakMm={k:float(v[j]) for k,v in fields.items()},
            dynamics=temporal(world,q,np.ones(len(p),bool),release,fps))
    put(out/"attribution.json",report)
    for key,values in report["variants"].items():
        print(key,values["stepAtPeakMm"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ("job_a","job_b","pair","clips","library","out"):
        parser.add_argument(k,type=Path)
    audit(**vars(parser.parse_args()))
