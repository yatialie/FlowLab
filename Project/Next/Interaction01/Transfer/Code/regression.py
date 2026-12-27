"""Synthetic transfer-only tests. Does not open a video or a production sample."""
import argparse
from pathlib import Path

from fit import np, Rot, k, save, read, generate, Solid, solve_anchor, smooth, verify_output, output, wait_points
from audit import audit


def simulated_input(root,n=58,fps=30):
    root.mkdir(parents=True,exist_ok=False)
    hands=root/"hands"
    vision=root/"vision"
    vision.mkdir()
    t=np.arange(n)/(n-1)
    approach=smooth((t-.08)/.25)*smooth((.92-t)/.25)
    arc=np.sin(np.clip((t-.39)/.22,0.,1.)*np.pi)**2
    centre=np.column_stack((arc*-3.,arc*1.7,8.+arc*5.))
    rot=Rot.from_rotvec(arc[:,None]*[.08,.21,-.10])
    pose=np.c_[centre,rot.as_quat()]
    phases=np.select([t<.28,t<.32,t<.68,t<.72],[0,1,2,3],default=4)
    rows=[dict(pose=x.tolist(),prop="observed") for x in pose]
    arms={}
    for side in k.SIDES:
        sign=1. if side=="R" else -1.
        basis=k.axes(np.array([0.,sign,0.]),np.array([1.,0.,0.]),side)
        pos=centre+rot.apply([-7.,sign*11.,0.])+(1.-approach[:,None])*[-8.,6.*sign,1.]
        q=rot.as_matrix() @ basis
        # The input has neutral, unbent digits. No contact-solver output
        # or target pose is fed back into its own test fixture.
        P,Q=k.fk(pos,q,np.zeros((n,21)))
        points=k.landmarks(P,Q)
        for i,r in enumerate(rows):
            r[side]=dict(points=points[i].tolist(),hand="observed",phase=int(phases[i]))
        arms[side]=(P,Q,np.ones(n,bool))
    views=[]
    for view in range(2):
        folder=hands/str(view)/"UserRuns"/"Near-Synthetic"/"Export"
        folder.mkdir(parents=True)
        k.export(folder/"Performance.ahp",arms,fps,np.zeros(n))
        np.savez_compressed(folder/"Hands.npz",obs=np.ones((n,2),bool),
                            valid=np.ones((n,2),bool),fps=fps)
        views.append(dict(video=f"synthetic{view}.mp4",roi=[0,0,100,100],
                          pose=[-25.,view*22.,15.,0.,0.,0.,1.]))
    job=dict(version=1,views=views,source=dict(shape="box",size_cm=[20.,16.,4.]))
    doc=dict(version=1,fps=fps,frames=n,status="ok",space="world",reasons=[],samples=rows,
             support=dict(normal=[0.,0.,1.],offset_cm=6.,source="estimated"))
    save(root/"job.json",job)
    save(vision/"solve.json",doc)
    return job,doc


def cases(root):
    from copy import deepcopy
    base=root/"samples"
    job,doc=simulated_input(base)
    reports={}
    def run(name,request,capture,fail=False):
        case=root/name
        case.mkdir()
        save(case/"job.json",request)
        save(case/"solve.json",capture)
        out=case/"output"
        m=generate(case/"job.json",base/"hands",case,out)
        if fail:
            assert m["status"]=="rejected" and not (out/"Performance.ahp").exists()
            reports[name]=dict(rejected=True)
            return
        assert m["status"]!="rejected",m
        clip=read(out/"clip.json")
        check=audit(out/"clip.json",case/"checks")
        assert check["restTranslationMaxMm"]<.001
        for s in k.SIDES:
            for span in check[s]["locks"]:
                assert span["driftMm"]<.001 and span["turnDeg"]<.001
            assert check[s]["selfCrossingFrames"]==0
            assert check[s]["all"]["triangleUnresolvedFrames"]==0
        reports[name]=dict(held={s:check[s]["owner"] for s in k.SIDES},status=m["status"])
        return clip
    retarget=dict(job,target=dict(shape="box",size_cm=[23.,18.,2.],color=[30,150,220]))
    dual=run("two",retarget,doc)
    assert "LR" in dual["object"]["owner"] and dual["object"]["size_cm"]==[23.,18.,2.]
    assert "support" in dual
    for side in "LR":
        single=deepcopy(doc)
        single.pop("support")
        for row in single["samples"]:
            row["L" if side=="R" else "R"]=dict(phase=-1,hand="missing",points=None)
        single_job=dict(job,target=dict(shape="cylinder",size_cm=[6.,6.,11.]))
        one=run("only"+side,single_job,single)
        assert side in one["object"]["owner"]
        assert not any(one["hands"]["L" if side=="R" else "R"])
    control=deepcopy(doc)
    for i,row in enumerate(control["samples"]):
        row["pose"]=doc["samples"][0]["pose"]
        for s in k.SIDES:
            row[s]["phase"]=(-1,0,1,3,4)[i%5]
    passive=run("no_hold",job,control)
    assert not any(passive["object"]["owner"]) and np.ptp(passive["object"]["pose"],axis=0).max()==0
    assert not passive["controls"]["wait_frames"]
    lost=deepcopy(doc)
    for i,row in enumerate(lost["samples"]):
        if i>=len(lost["samples"])//2:
            row["pose"],row["prop"]=None,"missing"
            row["R"]=dict(hand="missing",points=None,phase=-1)
            row["L"]["phase"]=-1
    partial=run("lost",job,lost)
    assert not partial["hands"]["R"][-1] and not partial["object"]["visible"][-1]
    assert partial["object"]["owner"][-1] is None and partial["status"]=="partial"
    for tag in ("missing_hands","missing_prop","disjoint","empty"):
        hidden=deepcopy(doc)
        for i,row in enumerate(hidden["samples"]):
            if tag in ("missing_hands","empty") or (tag=="disjoint" and 2*i<len(hidden["samples"])):
                for side in "RL":
                    row[side]=dict(hand="missing",points=None,phase=2)
            if tag in ("missing_prop","empty") or (tag=="disjoint" and 2*i>=len(hidden["samples"])):
                row.update(prop="missing",pose=None)
        result=run(tag,job,hidden,tag=="empty")
        if result:
            assert result["status"]=="partial" and not any(result["object"]["owner"])
    run("clock",job,dict(doc,fps=60.),True)
    run("invalid",dict(job,target=dict(shape="box",size_cm=[5.,0.,3.])),doc,True)
    run("rejected",job,dict(doc,status="rejected"),True)
    # Force a failure *after* valid independent searches, using a real AHP1
    # whose two wrists occupy the same place inside the solid. Neither side
    # may keep ownership just because its input label says it was holding.
    overlap=root/"overlap"
    overlap.mkdir()
    active=np.ones(3,bool)
    pose=np.tile([0.,0.,0.,0.,0.,0.,1.],(3,1))
    arms,locks,stats={},{},{}
    for s in k.SIDES:
        basis=k.axes(np.array([0.,1. if s=="R" else -1.,0.]),np.array([1.,0.,0.]),s)
        arms[s]=(*k.fk(np.zeros((3,3)),np.tile(basis,(3,1,1)),np.zeros((3,21))),active.copy())
        locks[s]=active.copy()
        stats[s]=dict(labels=np.full(3,"stable",dtype="<U24"),
                      grips=[dict(first=0,last=2,accepted=True)])
    trial=output(overlap,job["source"],30.,pose,active,arms,locks,"ok",[],np.zeros(3))
    verify_output(overlap,trial,locks,stats)
    assert trial["status"]=="partial" and not any(trial["object"]["owner"])
    assert not any(stats[s]["grips"][0]["accepted"] for s in k.SIDES)
    reports["world_conflict"]=dict(deactivated=True)
    # A wait may change control metadata only. A constant contact, gone
    # object, motion without a lock, or an unobserved hand cannot create it.
    n,fps=90,30
    t=np.arange(n)/fps
    radius=smooth((t-.4)/.5)*smooth((2.6-t)/.5)
    p=np.c_[radius,radius,radius*10]
    good=np.ones(n,bool)
    source=dict(n=n,fps=fps,doc=dict(samples=[dict(prop="observed") for i in range(n)],space="world"),
                pos=p,rot=np.tile(np.eye(3),(n,1,1)),dst=Solid(job["source"]),visible=good,
                obs={s:dict(good=good,direct=good) for s in "LR"})
    clip=dict(fps=fps,frames=n,object=dict(owner=["R" if .7<u<2.3 else None for u in t],
              pose=np.c_[p,np.tile([0.,0.,0.,1.],(n,1))].tolist()),controls=dict(wait_frames=[]))
    before=deepcopy(clip)
    waits=wait_points(source,clip)
    assert len(waits)==1 and 0<waits[0]["frame"]<n-1
    assert dict(clip,controls=dict(wait_frames=[]))==before
    assert not wait_points(dict(source,pos=np.zeros_like(p)),deepcopy(before))
    assert not wait_points(dict(source,visible=(t<.7)|(t>2.3)),deepcopy(before))
    assert not wait_points(dict(source,obs={s:dict(good=good,direct=~good) for s in "LR"}),deepcopy(before))
    assert not wait_points(source,dict(deepcopy(before),object=dict(owner=[None]*n)))
    reports["waits"]=dict(count=len(waits),negativeControls=4,clockUnchanged=True)
    save(root/"controls.json",reports)
    print("PASS",reports)


def sweep(root):
    cases=[("cylinder",[d,d,z]) for d,z in ((.5,20),(.8,13),(1.,8),(1.4,18),(2.,9),
             (3.,4),(5.,11),(8.,8),(13.,15),(25.,25))]
    cases+=[("box",dims) for dims in ((3,3,3),(4,7,.4),(15,10,.3),(19,15,.8),
            (25,19,1.5),(29,17,2.3),(24,16,4.5),(39,24,14),(12,10,10),(6,3,15),
            (3,1,18),(18,5,3),(50,45,40))]
    rows=[]
    for index,(shape,full) in enumerate(cases):
        solid=Solid(dict(shape=shape,size_cm=full))
        side="RL"[index%2]
        s=1. if side=="R" else -1.
        q=k.axes(np.array([0.,s,0.]),np.array([1.,0.,0.]),side)
        p=np.array([-7.,s*(solid.h[1]+3.),0.])
        obs={side:dict(local=p[None],axes=q[None],a=np.zeros((1,21))),
             "L" if side=="R" else "R":dict(good=np.zeros(1,bool),phase=np.array([-1]))}
        data=dict(src=solid,dst=solid,obs=obs)
        w,rot,a,ray,tips,hits,risk,dot,accepted=solve_anchor(data,side,0,1)
        row=dict(side=side,shape=shape,sizeCm=list(full),accepted=accepted,
                 tipMm=(tips*10.).tolist(),crossings=hits,unresolvedTriangles=risk,
                 normalDot=dot,wrist=w.tolist())
        if accepted:
            assert not (hits or risk) and dot<.55
        rows.append(row)
        print("fit" if accepted else "declined",side,shape,full,np.round(tips*10.,2),hits,risk,round(dot,2),flush=True)
    save(root/"sweep.json",dict(count=len(cases),accepted=sum(r["accepted"] for r in rows),samples=rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--sweep",action="store_true")
    args=parser.parse_args()
    args.out.mkdir(exist_ok=False,parents=True)
    (sweep if args.sweep else cases)(args.out)
