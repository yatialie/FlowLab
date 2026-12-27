"""Independent delivery checks and synthetic failure cases for the optional projection."""
import argparse
import csv
from copy import deepcopy
import json
from pathlib import Path
from project import k, np, Rot, Solid, decode, transforms, digest, write, support, smooth_lower


def synthetic():
    n=60
    normal=k.unit(np.array([.2,-.3,1.]))
    q=Rot.from_euler("zyx",[.47,.9,-.12])
    h=4.
    radius=1.8
    dist=7.
    local=normal @ q.as_matrix()
    expected=abs(local[2])*h+np.hypot(*local[:2])*radius
    t=np.linspace(0.,1.,n)
    gap=-.15-.3*np.sin(2.*np.pi*t)**2
    pos=(dist+expected+gap[:,None])*normal
    item=dict(fps=30,frames=n,support=dict(source="provided",normal=normal.tolist(),offset_cm=dist),
              object=dict(shape="cylinder",size_cm=[radius*2,radius*2,h*2],
                          visible=[True]*n,owner=[None]*n,pose=np.c_[pos,np.tile(q.as_quat(),(n,1))].tolist()),
              hands={s:[True]*n for s in "LR"})
    params=dict(confirm=True,radius=20.,anchor=None,max_mm=25.)
    projected=support(item,**params)
    assert np.allclose(projected["gap"],gap)
    assert np.min(gap+projected["delta"])>=-1.e-6
    # A shift-free control verifies that the solver never generates a lift.
    far=deepcopy(item)
    for v in far["object"]["pose"]:
        v[:3]=(np.array(v[:3])+normal).tolist()
    assert not np.any(support(far,**params)["delta"])
    off=deepcopy(item)
    off["object"]["visible"][n//2]=False
    assert support(off,**params)["delta"][n//2]==0.
    missing=deepcopy(item)
    missing["object"]["visible"][n//3:2*n//3]=[False]*(n//3)
    gravity=deepcopy(item)
    gravity["support"]["normal"]=[0.,0.,0.]
    unconfirmed=deepcopy(item)
    unconfirmed.pop("support")
    bad=deepcopy(item)
    bad["object"]["pose"][n//2][:3]=(pos[n//2]-normal*4.).tolist()
    tests=[("no_confirmation",item,dict(confirm=False)),("no_plane",unconfirmed,{}),
           ("invalid_normal",gravity,{}),("missing_interval",missing,{}),
           ("excessive_motion",bad,{}),("wrong_patch",item,dict(anchor=[1000.,0.,0.]))]
    rejected=[]
    for label,clip,opts in tests:
        try:
            support(clip,**dict(params,**opts))
        except ValueError:
            rejected.append(label)
        else:
            raise AssertionError(label)
    return dict(cylinder=True,clearUnmoved=True,gapUntouched=True,rejected=rejected)


def check(source,output,out):
    out.mkdir(exist_ok=False,parents=True)
    tests=synthetic()
    read=lambda path:json.loads(path.read_text(encoding="utf8"))
    a,b=read(source),read(output)
    projection=read(output.with_name("projection.json"))
    assert projection["sourceClip"]==digest(source)
    for key in ("version","rig","hands","fps","frames","support","controls"):
        assert a[key]==b[key]
    for key in set(a["object"])-{"pose"}:
        assert a["object"][key]==b["object"][key]
    eyes=np.array(a["object"]["visible"],bool)
    normal=k.unit(np.array(a["support"]["normal"],float))
    offset=float(a["support"]["offset_cm"])
    old,new=[np.asarray(doc["object"]["pose"]) for doc in (a,b)]
    assert np.array_equal(old[~eyes],new[~eyes]) and np.array_equal(old[:,3:],new[:,3:])
    delta=new[:,:3]-old[:,:3]
    assert np.max(np.linalg.norm(np.cross(delta,normal),axis=1))<1.e-8
    assert min(delta @ normal)>=-1.e-8
    solid=Solid(a["object"])
    rot=Rot.from_quat(old[:,3:]).as_matrix()
    plane=normal @ rot
    if solid.shape=="box":
        corners=(np.indices((2,2,2)).reshape(3,8).T*2.-1.)*solid.h
        bottom=new[:,:3] @ normal+(plane @ corners.T).min(1)-offset
    else:
        radial=np.sqrt(np.maximum(0.,1.-plane[:,2]**2))
        bottom=new[:,:3] @ normal-radial*solid.h[0]-abs(plane[:,2])*solid.h[2]-offset
    assert min(bottom[eyes])>=-1.e-7
    paths=source.with_name(a["rig"]["ahp"]),output.with_name(b["rig"]["ahp"])
    assert [digest(path) for path in paths]==[projection["sourceAhp"],projection["ahp"]]
    blobs=[path.read_bytes() for path in paths]
    assert blobs[0][:32*67]==blobs[1][:32*67]
    x,y=[np.frombuffer(raw,"<u4",offset=32*67).reshape(-1,463) for raw in blobs]
    allowed=np.zeros_like(x,bool)
    for j,s in enumerate("RL"):
        root=1+7*(1+j*33)
        allowed[:,root:root+3]=np.array(a["hands"][s])[:,None] & eyes[:,None]
    assert np.array_equal(x[~allowed],y[~allowed])
    p,q,_,_=decode(paths[0])
    p2,q2,_,_=decode(paths[1])
    assert np.array_equal(q,q2)
    tr,tr2=transforms(p,q),transforms(p2,q2)
    rows=[]
    joint=0.
    max_drift=0.
    outside=0
    with output.with_name("corrections.csv").open(encoding="utf8") as f:
        corrections=list(csv.DictReader(f))
    for j,s in enumerate("RL"):
        idx=slice(33*j,33*(j+1))
        locked=[s in (h or "") for h in b["object"]["owner"]]
        for i in range(len(x)):
            shift=np.linalg.norm(p2[i,idx]-p[i,idx],axis=1).max()
            if corrections[i][s+"_role"]=="unchanged":
                assert shift==0.
                outside+=1
            if not locked[i]:
                continue
            joint=max(joint,float(np.linalg.norm((p2[i,idx]-p[i,idx])-delta[i],axis=1).max()*10.))
            v=(k.WT @ tr[i,idx].transpose(0,2,1).reshape(-1,3)-old[i,:3]) @ rot[i]
            v2=(k.WT @ tr2[i,idx].transpose(0,2,1).reshape(-1,3)-new[i,:3]) @ rot[i]
            d=solid.sdf(v[:k.N])
            for finger,seg in zip(("index","middle","ring","little","thumb"),k.TIPS):
                vertex=np.argmin(np.where(k.SEG[:k.N]==seg,d,np.inf))
                drift=float(np.linalg.norm(v2[vertex]-v[vertex])*10.)
                max_drift=max(max_drift,drift)
                rows.append([i,s,finger,vertex,*v[vertex],*v2[vertex],drift,d[vertex]*10.])
    assert max_drift<.002 and joint<.002
    with (out/"contacts.csv").open("x",encoding="utf8",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("frame hand finger vertex old_x_cm old_y_cm old_z_cm new_x_cm new_y_cm new_z_cm drift_mm old_gap_mm".split())
        writer.writerows(rows)
    info=dict(source=digest(source),result=digest(output),synthetic=tests,minimumGapMm=float(min(bottom[eyes])*10.),
              heldPadSamples=len(rows),heldPadPeakChangeMm=max_drift,heldJointPeakChangeMm=joint,
              unchangedHandFrames=outside,dualHeld=b["object"]["owner"].count("LR"),
              missed=int((~eyes).sum()),unchangedControls=b["controls"])
    write(out/"verified.json",info)
    print(json.dumps(info))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("source","output","out"):
        parser.add_argument(name,type=Path)
    check(**vars(parser.parse_args()))
