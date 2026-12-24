"""Estimate Manny fingertip clearance from strongly weighted distal vertices in reference pose."""
from functools import lru_cache
from take import RUN,load,dump,unit,norm,split,basis,np,json,desktop
from contact import place
from UI04.observations import G,Q,static_hand,fill,DIGITS
from UI04.contour import swing
from UI07.surface_fit import separate
from scipy.spatial.transform import Rotation
import sys

@lru_cache(maxsize=1)
def geometry():
    mesh=load(RUN/"Distal.local.npz")
    data=json.loads((Q/"neutral.json").read_text(encoding="utf-8-sig"))
    neutral=np.array(data["transforms"])
    keys=data["bones"]
    reference=np.zeros((1,2,21,3))
    pads={}
    for h,side in enumerate("lr"):
        w=neutral[keys.index("hand_"+side),:3]
        for i,digit in enumerate(DIGITS):
            names=[f"{digit}_0{j}_{side}" for j in (1,2,3)]
            bones=neutral[[keys.index(name) for name in names]]
            points=reference[0,h,1+4*i:5+4*i]
            points[:3]=(bones[:,:3]-w)@G
            points[3]=points[2]+(1-2*h)*Rotation.from_quat(bones[2,3:7]).as_matrix()[:,0]@G*static_hand()[1][h,i,2]
            pads[h,i]=(mesh[names[2]]-bones[2,:3])@G
    return reference,pads

def posed(y):
    r,pads=geometry()
    # Same palm alignment and minimal swing order as FlowBridge/BakeCapture.cpp.
    wrist=basis(y)@basis(r).swapaxes(-1,-2)
    R=np.broadcast_to(wrist[:,:,None],(len(y),2,5,3,3))
    rest=np.diff(split(r),axis=3)
    for k in range(3):
        R=swing((R@rest[:,:,:,k,:,None])[...,0],y[:,:,2+k::4]-y[:,:,1+k::4])@R
    def vertices(t,h,k):
        return pads[h,k]@R[t,h,k].T+y[t,h,3+4*k]
    return vertices

def clear(y,events):
    vertex=posed(y)
    out=[separate(vertex(e["t"],e["h"],e["u"]),vertex(e["t"],e["k"],e["v"])) for e in events]
    return np.array([q[0] for q in out]),np.stack([q[1] for q in out])

def solve_contact(y,events):
    correction=np.zeros((len(events),3))
    desired=np.array([.007 if e["closed"] else max(.08,e["gap"]) for e in events])
    for it in range(5):
        z=place(y,events,False,correction)
        dist,axis=clear(z,events)
        correction+=.96*np.clip(desired-dist,-.75,.75)[:,None]*axis
        closed=desired<.01
        print("Manny distal",it,"mm",np.round(np.percentile(10*dist[closed],[0,50,100]),3),flush=True)
    return z

def summarize(y,events):
    dist,_=clear(y,events)
    groups={}
    for i in (0,1):
        sel=[idx for idx,e in enumerate(events) if e["h"]!=e["k"] and e["u"]==e["v"]==i and e["closed"]]
        groups[str(i)]=np.percentile(dist[sel]*10,[0,50,100]).tolist()
    tests=[dict(t=i,h=0,k=1,u=k,v=k) for i in [630,636,642,653] for k in [0,1]]
    groups["sampleMM"]=(10*clear(y,tests)[0]).reshape(-1,2).tolist()
    return groups

def check_manny(folder):
    info=json.loads((folder/"take.json").read_text())
    z=np.fromfile(folder/"input.flm",dtype="<f4",offset=20).reshape(-1,2,68)
    valid=z[:,:,0]>0
    x=z[:,:,1:64].reshape(len(z),2,21,3).copy()
    transforms=np.loadtxt(folder/"Frames/runtime.csv",delimiter=",")[:,1:].reshape(-1,7,7)
    optical=lambda a:(a-[0,12,160])[...,[0,2,1]]*[-1,-1,1]
    wrist=optical(transforms[:,1:3,:3])
    tip=optical(transforms[:,3:5,:3])
    err=norm(tip-x[:,:,7])[valid]*10
    print(folder.name,"Manny index_03 check mm",np.percentile(err,[50,99,100]),"642",norm(tip-x[:,:,7])[642]*10)
    # Account for any arm reach limit when estimating surface distances from rigid wrist targets.
    x=fill(x,valid)
    y=x+(wrist-x[:,:,0])[:,:,None]
    events=json.loads((desktop()/"Fingertips.json").read_text())["events"]
    return dict(runtimeWristShiftMm=np.percentile(norm(wrist-x[:,:,0])[valid]*10,[50,99,100]).tolist(),
                runtimeIPShiftMm=np.percentile(err,[50,99,100]).tolist(),gaps=summarize(y,events))

if __name__=="__main__":
    target=RUN/sys.argv[1]
    for name in sys.argv[2:]:
        report=check_manny(target/name)
        dump(target/name/"estimate.json",report)
        print(report)
