"""Post-export QA only. No playback evidence is imported by the retargeter."""
import argparse
import csv
import json
from inspect_grip import Path, R, np, ahp, digest, section, surfaces, unpack, skincheck, WT, N
from model import SEG, V, gap, NAMES


def peak(x, frames):
    if not len(x):
        return None
    i = np.argmax(x)
    return {"value": float(x[i]), "frame": int(frames[i])}


def angles(rel):
    return np.rad2deg(R.from_matrix(rel.reshape(-1,3,3)).magnitude()).reshape(rel.shape[:-2])


def continuous(valid):
    return np.flatnonzero(np.diff(np.r_[False, valid, False])).reshape(-1, 2)


def check(folder, output, clips=None):
    fields = [s.strip() for s in (folder/"bones.txt").read_text(encoding="utf-8-sig").splitlines()]
    if [s.lower() for s in fields] != [s.lower() for s in ahp.names]:
        raise ValueError("Wrong bone order")
    reader = np.dtype([("index", "<i4"), ("bones", "<f4", (66,7))])
    arr = np.fromfile(folder/"UE-pose.bin", reader)
    poses = arr["bones"].astype(float)
    with (folder/"runtime.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    ids = np.arange(len(rows))
    if not len(rows) or [int(r["frame"]) for r in rows] != list(ids) or not np.array_equal(ids,arr["index"]):
        raise ValueError("Missing or duplicate frame")
    column = lambda key: np.array([float(r[key]) for r in rows])
    vec = lambda prefix: np.column_stack([column(prefix+k) for k in "xyz"])
    if not np.isfinite(poses).all():
        raise ValueError("Non-finite game output")
    cup = vec("c")
    qcup = R.from_quat(np.column_stack([column("cq"+k) for k in "xyzw"])).as_matrix()
    qmesh = R.from_quat(poses[:, :, 3:].reshape(-1,4)).as_matrix().reshape(len(rows),66,3,3)
    p = (poses[:,:,:3]-cup[:,None]) @ qcup
    q = qcup[:,None].swapaxes(-1,-2) @ qmesh @ ahp.Y
    available = column("valid") != 0
    held = column("attached") == 1
    slot = column("slot")
    result = dict(frames=len(ids), inputs={f:digest(folder/f) for f in ["runtime.csv", "UE-pose.bin", "bones.txt"]})
    output.mkdir(exist_ok=False, parents=True)
    for which, name, scale in [(0,"Normal",1.),(1,"Small",.8)]:
        test = slot == which
        if not test.any():
            continue
        mask = test & available
        group = {"frames": int(test.sum()), "usable": int(mask.sum()),
                 "parked": int((test & ~available).sum())}
        result[name] = group
        all_frames = ids[test]
        # A flat base disc of radius 3.8g, tangent to z=0 in its local frame.
        # Nominal tabletop z=0 overbounds the laminate (-0.005 cm).
        bottom = 10.*(cup[test,2] - 3.8*scale*np.linalg.norm(qcup[test,2,:2],axis=1))
        lo,hi = np.argmin(bottom), np.argmax(bottom)
        group["bottom"] = dict(minMm=float(bottom[lo]),frame=int(all_frames[lo]),
                               maxMm=float(bottom[hi]),peakFrame=int(all_frames[hi]),
                               finalMm=float(bottom[-1]), belowMinusPointOneMm=int((bottom < -.1).sum()))
        if not mask.any():
            continue
        physical = list(surfaces(p[mask], q[mask], False, scale))
        for i, stats in zip(ids[mask], physical):
            stats.update(frame=int(i), attached=bool(held[i]), phase=int(rows[i]["phase"]))
        with (output/(name+".csv")).open("x", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(physical[0]))
            writer.writeheader()
            writer.writerows(physical)
        group.update(hold=section([s for s in physical if s["attached"]]),
                     transition=section([s for s in physical if not s["attached"]]))
        mats = skincheck.mtx(p[mask],q[mask])
        back = (SEG[:N]==0) & (V[:N,0] > 0)
        checked = [np.flatnonzero(back)] + [np.flatnonzero(SEG[:N]==i) for i in (4,7,10,13,16)]
        wall,table = [],[]
        for frame, m in zip(ids[mask],mats):
            v = WT @ m[:33].transpose(0,2,1).reshape(-1,3)
            d = gap(v, scale)*10.
            wall.append([float(d[idx].min()) for idx in checked])
            table.append(float((v @ qcup[frame,2]+cup[frame,2]).min()*10.))
        group["patches"] = {}
        for label, measured in zip(["dorsalPalmProxy", *NAMES, "handTable"],[*np.array(wall).T, table]):
            k=int(np.argmin(measured))
            group["patches"][label] = dict(minMm=float(measured[k]),frame=int(ids[mask][k]),
                                           penetrationMm=max(0.,float(-measured[k])))
        consecutive = ids[1:][mask[1:] & mask[:-1]]
        translation = np.linalg.norm(np.diff(poses[:,0,:3],axis=0),axis=-1)*10.
        turn = angles(qmesh[1:,0] @ qmesh[:-1,0].swapaxes(-1,-2))
        group["step"] = dict(mm=peak(translation[consecutive-1],consecutive),
                             deg=peak(turn[consecutive-1],consecutive))
        group["stability"] = []
        for a,b in continuous(mask & held):
            drift = np.linalg.norm(p[a:b,0]-p[a,0],axis=-1)*10
            angle = angles(q[a:b,0] @ q[a,0].T)
            jump = np.linalg.norm(p[a,0]-p[a-1,0])*10 if a>0 and mask[a-1] else None
            group["stability"].append(dict(first=int(a),last=int(b-1),
                                           driftMm=peak(drift,ids[a:b]),rotationDeg=peak(angle,ids[a:b]),
                                           attachRelativeJumpMm=None if jump is None else float(jump)))
        if clips is not None:
            stream = clips/("S2A_"+name+".ahp")
            source_p, source_q, fps, _ = unpack(stream)
            ticks = column("sensor").astype(int)
            if not np.array_equal(ticks, ids) or len(ids)!=len(source_p):
                raise ValueError("Game readback differs from S2 clock")
            d = np.linalg.norm((p-source_p)[mask,:33],axis=-1)*10
            a = angles((q @ source_q.swapaxes(-2,-1))[mask,:33])
            group["sourceSha256"] = digest(stream)
            group["delivery"] = dict(peakMm=peak(d.max(1),ids[mask]),peakDeg=peak(a.max(1),ids[mask]))
    (output/"replay.json").write_text(json.dumps(result, indent=2, allow_nan=False),encoding="utf8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--s2", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.folder,args.output,args.s2),indent=2))
