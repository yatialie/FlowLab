"""Independent regression runner for C01. UI07 detections and contact proposals are fixed."""
from take import read, RUN, split, norm, np
from shape import import_profile, static_hand, compatible
from model import solve
import argparse

def run(variant,folder,profile,steps=115):
    a,b,m,f,d,aux,old,events,focal = read()
    base = static_hand()
    sh = import_profile(profile)
    if not all(compatible(sh,d,a,f["valid"] & ~f["secondary"])):
        raise ValueError("档案和观测不一致，请保留现有 UI07 输出")
    shapes = dict(generic=base,length=(base[0],sh[1]),roots=sh,local=sh)
    candidate = shapes[variant]
    guide = solve(a,b,m,f,aux,focal,candidate,hinges=variant=="local",steps=steps)
    folder.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(folder/"guide.npz",guide=guide,roots=candidate[0],lengths=candidate[1],valid=f["valid"])
    return guide

if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("variant",nargs="+",choices=["generic","length","roots","local"])
    p.add_argument("--prefix",default="Test")
    p.add_argument("--profile",default=RUN/"hands.local.json")
    p.add_argument("--steps",default=115,type=int)
    args = p.parse_args()
    for var in args.variant:
        print(var,flush=True)
        run(var,RUN/(args.prefix+"-"+var),args.profile,args.steps)
