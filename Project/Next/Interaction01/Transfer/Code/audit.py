"""Decode a written AHP1 and independently measure fixed skin and rigid locks.

The checker reads the deliverable only. It never sends its results to Vision.
"""
import argparse
import csv
import json
import struct
from pathlib import Path

import kinematics as k
from kinematics import Rot, np, stream
from grasp import Solid


def decode(path):
    data=path.read_bytes()
    magic,version,n,bones,fps=struct.unpack_from("<4siiif",data)
    if (magic,version,bones)!=(b"AHP1",1,66) or n<1 or not 1.<=fps<=240.:
        raise ValueError("Unexpected AHP1 format")
    if any(data[(i+1)*32:(i+2)*32].rstrip(b"\0")!=key.encode() for i,key in enumerate(stream.names)):
        raise ValueError("Unexpected bone order")
    f=np.frombuffer(data,"<f4",offset=(bones+1)*32).reshape(n,bones*7+1)
    local=f[:,1:].reshape(n,66,7).astype(float)
    if not np.isfinite(f).all() or abs(np.linalg.norm(local[:,:,3:],axis=-1)-1.).max()>1.e-5:
        raise ValueError("Invalid transform")
    children=np.flatnonzero(np.asarray(stream.par)>=0)
    parents=np.asarray(stream.par)[children]
    expected=(stream.rest[children]-stream.rest[parents]) @ stream.Y
    bind_error=np.linalg.norm(local[:,children,:3]-expected,axis=-1)
    p=local[:,:,:3].copy()
    q=Rot.from_quat(local[:,:,3:].reshape(-1,4)).as_matrix().reshape(n,66,3,3)
    for idx in children:
        parent=stream.par[idx]
        p[:,idx]=p[:,parent]+(q[:,parent] @ p[:,idx,:,None])[...,0]
        q[:,idx]=q[:,parent] @ q[:,idx]
    canonical=q @ stream.Y
    canonical[:,33:]=canonical[:,33:] @ np.diag(k.xflips[1])
    return p,canonical,fps,float(bind_error.max()*10.)


def transforms(p,q):
    shift=p-(q @ np.tile(k.A,(2,1))[...,None])[...,0]
    return np.ascontiguousarray(np.concatenate((q,shift[...,None]),-1),"f")


def triangle_risk(points,solid):
    """Count triangles not certified outside the solid by separating planes."""
    # Discard triangles whose vertices all lie beyond a common box face.
    code=np.zeros(len(points),dtype=np.uint8)
    for i,h in enumerate(solid.h):
        code|=(points[:,i]>h).astype(np.uint8)<<(2*i)
        code|=(points[:,i]<-h).astype(np.uint8)<<(2*i+1)
    a,b,c=k.skincheck.F.T
    pending=(code[a]&code[b]&code[c])==0
    if not pending.any():
        return 0
    tri=points[k.skincheck.F[pending]]
    if solid.shape=="cylinder":
        normal=k.unit(tri[:,:,:2].mean(1))
        reach=(tri[:,:,:2]*normal[:,None]).sum(2).min(1)
        tri=tri[reach<=solid.h[0]]
    if not len(tri):
        return 0
    edges=np.roll(tri,1,axis=1)-tri
    normals=np.cross(edges[:,0],edges[:,1])[:,None]
    planes=np.concatenate((normals,np.cross(edges[:,:,None],np.eye(3)).reshape(len(tri),9,3)),1)
    span=tri @ planes.swapaxes(1,2)
    outside=np.maximum(span.min(1),-span.max(1))>solid.extent(planes)
    return int((~outside.any(1)).sum())


def worst(values,index,high=True):
    if not len(index):
        return None
    j=(np.argmax(values) if high else np.argmin(values))
    return dict(frame=int(index[j]),value=float(values[j]))


def distribution(x):
    if not len(x):
        return None
    return dict(min=float(np.min(x)),median=float(np.median(x)),
                p95=float(np.percentile(x,95.)),max=float(np.max(x)))


def physical(p,q,clip,folder=None,invalid=None):
    n=len(p)
    solid=Solid(clip["object"])
    pose=np.asarray(clip["object"]["pose"])
    centre=pose[:,:3]
    rot=Rot.from_quat(pose[:,3:]).as_matrix()
    visible=np.asarray(clip["object"]["visible"],bool)
    valid=np.column_stack([clip["hands"][s] for s in k.SIDES])
    owned=np.column_stack([[s in (owner or "") for owner in clip["object"]["owner"]] for s in k.SIDES])
    if (owned & (~valid | ~visible[:,None])).any():
        raise ValueError("A missing hand or prop claims a grip")
    tr=transforms(p,q)
    cross=k.skincheck.run(tr,valid,threads=2)[:,:,0]
    pair=cross[:,56:].sum(1)
    summary=dict(interHandFrames=int((pair>0).sum()),maxInterHandTriangles=int(pair.max(initial=0)))
    support=clip.get("support")
    if support:
        normal=np.asarray(support["normal"])
        offset=support["offset_cm"]
        below=(centre @ normal-solid.extent(normal @ rot)-offset)*10.
        summary["objectSupportMm"]=distribution(below[visible])
    rows=[]
    pts=np.full((n,2,21,3),np.nan)
    for j,side in enumerate(k.SIDES):
        first=j*33
        active,locked=valid[:,j],owned[:,j]
        self_contact=cross[:,j*28:(j+1)*28].sum(1)
        wrist=p[:,first]
        angle=q[:,first]
        cp=np.flatnonzero(active[1:] & active[:-1])+1
        diff=np.linalg.norm(wrist[cp]-wrist[cp-1],axis=-1)*10.
        turn=np.degrees(Rot.from_matrix(angle[cp] @ angle[cp-1].swapaxes(1,2)).magnitude()) if len(cp) else np.empty(0)
        triple=cp[(cp>1)&active[cp-2]]
        acc=np.linalg.norm(wrist[triple]-2.*wrist[triple-1]+wrist[triple-2],axis=-1)*10.*clip["fps"]**2
        slips=[]
        rel=((wrist-centre)[:,None] @ rot)[:,0]
        orientation=rot.swapaxes(1,2) @ angle
        for b,e in k.runs(locked):
            drift=np.linalg.norm(rel[b:e]-rel[b],axis=1)
            arc=Rot.from_matrix(orientation[b:e] @ orientation[b].T).magnitude()
            slips.append(dict(start=int(b),end=int(e-1),driftMm=float(drift.max()*10.),
                              turnDeg=float(np.degrees(arc.max()))))
        stats=dict(valid=int(active.sum()),owner=int(locked.sum()),selfCrossingFrames=int((self_contact>0).sum()),
                   wristStepMm=distribution(diff),worstStepMm=worst(diff,cp),worstTurnDeg=worst(turn,cp),
                   worstAccelMmS2=worst(acc,triple),locks=slips)
        pts[active,j]=k.landmarks(p[active,first:first+17],q[active,first:first+17])
        measures=np.full((n,7),np.nan)
        risks=np.zeros(n,int)
        table=np.full(n,np.nan)
        for i in np.flatnonzero(active & visible):
            v=k.WT @ tr[i,first:first+33].transpose(0,2,1).reshape(-1,3)
            if support:
                table[i]=((v @ normal).min()-offset)*10.
            loc=(v-centre[i]) @ rot[i]
            distance=solid.sdf(loc)*10.
            risks[i]=triangle_risk(loc,solid)
            pads=[distance[:k.N][k.SEG[:k.N]==b].min() for b in k.TIPS]
            measures[i]=[distance[:k.N].min(),distance[k.N:].min(),*pads]
        if support:
            stats["handSupportMm"]=distribution(table[active & visible])
        if invalid is not None:
            contact=(measures[:,-1]<=1.8)&(measures[:,2:6].min(1)<=1.8)
            bad=(self_contact>0)|(pair>0)|(risks>0)|(measures[:,:2].min(1)<0.)
            if support:
                bad|=locked & ((table<-.1)|(below<-.1))
            invalid[:,j]=bad | (locked & ~contact)
        for key,mask in (("all",active),("rigid",locked),("unlocked",active & ~locked)):
            ids=np.flatnonzero(mask & visible)
            lr=np.flatnonzero(mask[1:] & mask[:-1])+1
            samples=measures[ids]
            two=((samples[:,-1]>=0.)&(samples[:,-1]<=1.)
                 & ((samples[:,2:6]>=0.)&(samples[:,2:6]<=1.)).any(1))
            stats[key]=dict(tested=len(ids),skinMm=worst(samples[:,0],ids,False),
                            nailMm=worst(samples[:,1],ids,False),
                            triangleUnresolvedFrames=int((risks[ids]>0).sum()),
                            selfCrossingFrames=int((self_contact[ids]>0).sum()),
                            thumbAndAnotherWithin1mm=int(two.sum()),
                            peakStepMm=worst(np.linalg.norm(wrist[lr]-wrist[lr-1],axis=-1)*10.,lr))
        summary[side]=stats
        for i in range(n):
            rows.append([i,side,int(active[i]),int(visible[i]),int(locked[i]),int(self_contact[i]),
                         int(pair[i]),int(risks[i]),*[float(v) if np.isfinite(v) else "" for v in measures[i]],
                         float(table[i]) if np.isfinite(table[i]) else ""])
    if folder and (invalid is None or not invalid.any()):
        with (folder/"geometry.csv").open("x",encoding="utf8",newline="") as f:
            csv_out=csv.writer(f)
            csv_out.writerow(("frame side hand_visible object_visible rigid self_triangles between_triangles "
                              "unresolved_triangles skin_mm nail_mm index_mm middle_mm ring_mm little_mm thumb_mm "
                              "support_gap_mm").split())
            csv_out.writerows(rows)
        np.savez_compressed(folder/"world_points.npz",points_cm=pts,side=np.array(list(k.SIDES)),
                            valid=valid,held=owned,pose=pose,prop=visible,fps=clip["fps"])
    return summary


def audit(path, out):
    clip=json.loads(path.read_text(encoding="utf-8-sig"))
    p,q,fps,error=decode(path.with_name(clip["rig"]["ahp"]))
    if len(p)!=clip["frames"] or abs(fps-clip["fps"])>.002 or error>.01:
        raise ValueError("Clock, frame count or rest translations changed")
    out.mkdir(parents=True,exist_ok=False)
    summary=dict(frames=len(p),fps=fps,restTranslationMaxMm=error,**physical(p,q,clip,out))
    (out/"summary.json").write_text(json.dumps(summary,allow_nan=False,indent=2),encoding="utf8")
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    result=audit(args.clip,args.out)
    print(json.dumps(result,indent=2))
