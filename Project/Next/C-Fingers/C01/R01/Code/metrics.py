"""Frozen UI07 comparison in pixel and angular space. No reference enters the solver."""
from take import np, SIX, RUN, read, split, load, norm, unit, dump
from assess import ref, center, project, rot, TIPS
from scipy.optimize import linear_sum_assignment
import json

def turns(x):
    ds = unit(np.diff(split(x),axis=3))
    return np.rad2deg(np.arccos(np.clip((ds[...,1:,:]*ds[...,:-1,:]).sum(-1),-1,1)))

def net(x):
    ds = unit(np.diff(split(x),axis=3))
    return np.rad2deg(np.arccos(np.clip((ds[...,0,:]*ds[...,2,:]).sum(-1),-1,1)))

class Measure:
    def __init__(self,take):
        a,b,m,f,d,aux,old,events,focal = take
        self.mask = f["valid"]
        self.a,self.b,self.m,self.d = a,b,m,d
        j = m["aux_id"]
        self.g = [ref("A"),ref("B")[j]]
        self.K = aux["K"][j].copy()
        self.K[:,0,0]=self.K[:,1,1]=focal
        self.width = [d["width"],aux["width"]]
        self.good = (load(SIX/"mono.npz")["valid"] & load(SIX/"B/fit.npz")["valid"][j] &
                     m["common"][:,None] & np.isfinite(self.g[0][:,:,0,0]) & np.isfinite(self.g[1][:,:,0,0]))
        self.old = old
        self.metric = self.errors(old["camera"])[0]

    def errors(self,x):
        m = self.m
        pa = project(x,self.d["K"])
        pb = project(rot(x-m["center"][:,None,None],m["rot"]),self.K)+m["drift_px"][:,None,None]
        residual = [norm((p-center(p))-(q-center(q)))/w*100 for p,q,w in zip([pa,pb],self.g,self.width)]
        return (residual[0]+residual[1])*.5, pa, pb

    def score(self,x,verbose=True):
        diff,pa,pb = self.errors(x)
        err = diff[:,:,TIPS]
        delta = (err-self.metric[:,:,TIPS]).mean(-1)
        y = turns(x)
        ok = self.good
        proj = norm(pa[:,:,4]-self.a["uv"][:,:,4])[self.mask&self.a["obs"]]
        sides = {}
        for role,mask in [("all",ok),("L",ok&[True,False]),("R",ok&[False,True])]:
            sides[role] = dict(n=int(mask.sum()),mean=float(err[mask].mean()),
                better=int((delta[mask]<-1.e-5).sum()),worse=int((delta[mask]>1.e-5).sum()),
                perDigit=err[mask].mean(0).tolist(),jointMean=diff[mask][:,1:].mean(0).reshape(5,4).mean(1).tolist(),
                rawA=norm(pa-self.g[0])[mask][:,TIPS].mean(0).tolist(),rawB=norm(pb-self.g[1])[mask][:,TIPS].mean(0).tolist())
        valid = self.mask
        adj = valid[1:]&valid[:-1]
        dd = np.abs(np.diff(y,axis=0))[adj]
        report = dict(projection=sides,tipA_est=np.percentile(proj,[50,90]).tolist(),
                largeIP=int(((y[:,:,0,1]>90)&valid).any(1).sum()),
                thPercentiles=np.percentile(y[valid][:,0],[50,90,100],axis=0).tolist(),
                bendChange90=np.percentile(dd,90,axis=0).tolist(),
                jumps25=(dd.max(-1)>25).sum(0).tolist(),f642=y[642,:,0].tolist(),netA=net(pa)[642,:,0].tolist(),
                netB=net(pb)[642,:,0].tolist())
        if verbose:
            print("all",round(err[ok].mean(),4),"fingers",err[ok].mean(0).round(3),"worse",sides["all"]["worse"],
                 "tipA",np.round(report["tipA_est"],2),"IP>90",report["largeIP"],"F642",y[642,1,0].round(1),
                 "proj",np.round(report["netA"],1),"jumps",report["jumps25"])
        return report

if __name__=="__main__":
    import sys
    take = read()
    track = Measure(take)
    scores = {}
    for name in ["guide","camera","rig"]:
        print(name,end=" ")
        scores[name]=track.score(track.old[name])
    for folder in sys.argv[1:]:
        print(folder,end=" ")
        scores[folder]=track.score(load(RUN/folder/"guide.npz")["guide"])
    dump(RUN/"ablation.json",scores)
