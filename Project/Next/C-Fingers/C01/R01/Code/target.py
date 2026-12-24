"""Build a fresh Contour8 export and check its motion before starting UE."""
import argparse
from take import read, load, dump, desktop, RUN, norm, np, split
from contact import place,preview,ordered
from metrics import Measure,turns
from stream import pack,resolve
from UI04.palm import world
from UI07.surface_fit import transforms,clearance
from skincheck import run,mtx,pairs0

def check_mesh(p,q,valid,events,folder):
    mats = transforms(p,q)
    gap = clearance(mats,events)[0]*10
    skin = clearance(mats,events,False)[0]*10
    labels = np.array([e["u"] if e["u"]==e["v"] and e["h"]!=e["k"] else 5 if e["h"]==e["k"] else 6 for e in events])
    closed = np.array([e["closed"] for e in events])
    info = {}
    for i,name in [(0,"thumb"),(1,"index"),(5,"pinch"),(6,"other")]:
        sel = closed & (labels==i)
        if sel.any():
            info[name]=dict(n=int(sel.sum()),skin=np.percentile(skin[sel],[0,50,100]).tolist(),
                         nail=np.percentile(gap[sel],[0,50,100]).tolist())
            print(name,"skin",np.round(info[name]["skin"],3),"nail",np.round(info[name]["nail"],3))
    z = run(mtx(p,q),np.ascontiguousarray(valid),3)[:,:,0]
    info["collisions"] = dict(any=int((z.max(1)>0).sum()),within=int((z[:,:56].max(1)>0).sum()),
        cross=int((z[:,56:].max(1)>0).sum()),peak=int(z.max()),large=int((z.max(1)>=20).sum()))
    print(info["collisions"],flush=True)
    print("top",[(pairs0[i].tolist(),int((z[:,i]>0).sum())) for i in np.argsort((z>0).sum(0))[::-1][:6]])
    np.savez_compressed(folder/"mesh.npz",hits=z,skin=skin,nail=gap)
    dump(folder/"mesh.json",info)
    return info

def build(folder,dest,clean=False,rescale=False):
    take = read()
    a,b,m,f,d,aux,old,events,focal=take
    value = load(folder/"guide.npz")
    guide = value["guide"]
    valid = f["valid"]
    out = desktop()
    orig = load(out/"Hands.npz")
    capture = load(out/"Capture.npz")
    ratio = float(old["ratio"])
    if rescale:
        from surface import input0
        # Match functional digit reach. Same focal length, wrist image, camera and mesh.
        ratio = float(np.median(norm(input0["E"]).sum(1)[[4,0,1,2,3]]/value["lengths"].sum(-1)))
    print("scene ratio",ratio,flush=True)
    assert np.array_equal(orig["valid"],valid)
    assert np.allclose(orig["xyz"][valid],old["camera"][valid]/100)
    assert all(valid[e["t"],e["h"]] and valid[e["t"],e["k"]] for e in events)
    x = place(guide,events)
    assert np.array_equal(x[:,:,0],f["camera"][:,:,0])
    assert np.max(abs(norm(np.diff(split(x),axis=3))-value["lengths"]))<1.e-4
    prepare = None
    if clean:
        from separation import separate
        prepare = separate
    rig = preview(x,events,orig,ratio,prepare)
    y = ordered(rig)
    assert np.max(norm(y[:,:,0]-x[:,:,0]*ratio)[valid])<1.e-4
    assert np.max(abs(turns(guide)-turns(y))[valid])<.05
    assert np.max(abs(norm(np.diff(split(y),axis=3))-norm(np.diff(split(old["rig"]),axis=3)))[valid])<1.e-4
    dest.mkdir(parents=True,exist_ok=False)
    orig["xyz"][valid] = x[valid]/100.
    capture["camera_m"][valid]=x[valid]/100.
    capture["world_m"][valid]=world(x,d)[valid]/100.
    ph = x@d["K"][:,None].swapaxes(-2,-1)
    orig["uv"][f["secondary"]] = (ph[...,:2]/ph[...,2:].clip(.01))[f["secondary"]]
    np.savez_compressed(dest/"Hands.npz",**orig)
    np.savez_compressed(dest/"Capture.npz",**capture)
    np.savez_compressed(dest/"delivery.npz",**rig)
    pack(rig,dest/"Performance.ahp",False,dest/"animation.npz")
    np.savez_compressed(dest/"RigTargets.npz",cm=np.where(valid[...,None,None],y,np.nan))
    scorer = Measure(take)
    print("camera",flush=True)
    scores = {"camera":scorer.score(x),"ratio":ratio}
    print("rig, A only for display",flush=True)
    scores["rig"] = scorer.score(y)
    dump(dest/"scores.json",scores)
    p,q,*_ = resolve(rig)
    check_mesh(p,q,rig["valid"],events,dest)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("dest")
    parser.add_argument("--clean",action="store_true")
    parser.add_argument("--rescale",action="store_true")
    args=parser.parse_args()
    build(RUN/args.source,RUN/args.dest,args.clean,args.rescale)
