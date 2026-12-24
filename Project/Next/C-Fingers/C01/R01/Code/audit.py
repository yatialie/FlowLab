"""Post-run checks. No reference, frame number or body label below is read by inference."""
import csv
import sys
import numpy as np
from take import load, RUN, REVIEW, read, desktop, dump, split, basis, unit, norm, SIX, json
from metrics import turns, net, Measure
from assess import center, project, TIPS
from scipy.optimize import linear_sum_assignment
from meshcheck import read as gameplay
from UI07.surface_fit import transforms, clearance
from skincheck import run,mtx

def samples(x):
    return np.round(np.nanpercentile(x,[50,90,100]),5).tolist()

def evaluate(src):
    take=read()
    a,b,m,f,d,aux,old,events,focal=take
    valid=f["valid"]
    reference=Measure(take)
    keep=reference.good
    new=load(src/"Capture.npz")
    refcap=load(desktop()/"Capture.npz")
    for key in ["valid","time","frameId","playback_index","wrist_inferred","K","R","depth_state"]:
        assert np.array_equal(new[key],refcap[key]), key
    assert np.allclose(refcap["camera_m"][:,:,0][valid],new["camera_m"][:,:,0][valid])
    xyz=load(src/"Readback/bones.npz")
    probes=[dict(t=i,h=0,k=1,u=j,v=j) for i in range(len(valid)) if valid[i].all() for j in (0,1)]
    info={}
    detail=[]
    for label,folder,field,p in [("UI07",desktop(),"before",old["camera"]),("C01",src,"after",new["camera_m"]*100)]:
        z=xyz[field]
        metric=reference.score(p,False)
        cost,pa,pb=reference.errors(p)
        metric["fiveTipPercentiles"]=samples(cost[keep][:,TIPS])
        for name,pred,g in zip(["A","B"],[pa,pb],reference.g):
            diff=norm((pred-center(pred))-(g-center(g)))[keep][:,TIPS]
            metric[name]={"meanPx":float(diff.mean()),"medianP90Max":samples(diff)}
        hand=project(z,d["K"])
        axis=turns(z)
        raw=unit(np.diff(split(z),axis=3))
        area=np.cross(raw[:,:,:,0],raw[:,:,:,1])
        slope=np.abs(np.rad2deg(np.arcsin((unit(area)*raw[:,:,:,2]).sum(-1).clip(-1,1))))
        visible=valid & (axis[:,:,0,0]>10)
        metric["UEthumbOffPlane"]=samples(slope[:,:,0][visible])
        metric["UEthumbOffPlaneN"]=int(visible.sum())
        delta=net(hand)[:,:,0]-net(a["uv"])[:,:,0]
        direct=valid&~f["secondary"]
        metric["AthumbNet2D"]=samples(abs(delta[direct]))
        metric["UEthumbIP"]=samples(axis[valid][:,0,1])
        metric["net642"]=net(hand)[642,:,0].tolist()
        metric["wristMaxDeltaMm"]=float(np.max(norm(new["camera_m"][:,:,0]-refcap["camera_m"][:,:,0])[valid])*1000)
        mask=np.isfinite(reference.g[0][:,:,0,0])&valid
        metric["UEtipPx"]=samples(norm(hand-reference.g[0])[mask][:,TIPS])
        poses=gameplay(folder)
        mat=transforms(*poses[:2])
        skin=clearance(mat,probes,False)[0]*10
        nail=clearance(mat,probes,True)[0]*10
        gaps=np.full((len(valid),2),np.nan)
        for e,q in zip(probes,skin):
            gaps[e["t"],e["u"]]=q
        if label=="UI07":
            hits=run(mtx(*poses[:2]),np.ascontiguousarray(poses[2]),3)[:,:,0]
        else:
            hits=load(src/"Readback/mesh.npz")["hits"]
        metric["intersectionFrames"]=np.where(hits.max(axis=1)>0)[0].tolist()
        metric["interHandFrames"]=np.where(hits[:,56:].max(axis=1)>0)[0].tolist()
        metric["selectedGapsMM"]={str(i):gaps[i].tolist() for i in [630,636,642,648,653]}
        metric["indexJumps25"]=[(int(i+1),"LR"[h]) for i,h in zip(*np.nonzero((np.abs(np.diff(axis[:,:,1],axis=0))>25).any(-1)))]
        metric["examples"]={str(i):axis[i,:,0].round(3).tolist() for i in [137,190,491,541,574,630,636,642,653]}
        pixels=json.loads((SIX/"outline.json").read_text())
        for view,tags in enumerate([pa,pb,hand]):
            errs=[]
            for key,rows in pixels.items():
                t=int(key)
                for row,shape in enumerate(rows):
                    v,h=divmod(row,2)
                    if v!=view%2 or not valid[t,h] or not shape:continue
                    pos=(np.array(shape)+[160,190])*2 if v==0 else np.array(shape)+[320,175]
                    diff=norm(pos[:,None]-tags[t,h,TIPS][None])
                    errs.extend(diff[linear_sum_assignment(diff)])
            metric[["manualA","manualB","manualUE"][view]]={"n":len(errs),"mean":float(np.mean(errs)),"px":samples(errs)}
        for i,h in np.ndindex(valid.shape):
            state="missing" if not valid[i,h] else "inferred-wrist" if f["secondary"][i,h] else "direct"
            detail.append([label,i,round(i/30,5),"LR"[h],state,*np.round(axis[i,h,0],4),
                round(net(hand[i:i+1])[0,h,0],4),round(net(a["uv"][i:i+1])[0,h,0],4) if state=="direct" else "",
                *np.round(gaps[i],5),int(hits[i,:56].max()>0),int(hits[i,56:].max()>0),
                round(cost[i,h,TIPS].mean(),6) if keep[i,h] else ""])
        info[label]=metric
        print(label,"A/B px",metric["A"]["meanPx"],metric["B"]["meanPx"],
              "gaps",np.round(list(metric["selectedGapsMM"].values()),3).tolist(),
              "mesh",len(metric["intersectionFrames"]),len(metric["interHandFrames"]),flush=True)
    dump(src/"Readback/report.json",info)
    with (REVIEW/"Frames.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["版本","主机帧","秒","手侧","状态","拇指近掌转角_deg","拇指末段转角_deg","UE首末方向差_deg","主机检测首末方向差_deg","双手拇指皮肤间隙_mm","双手食指皮肤间隙_mm","本帧同手相交","本帧跨手相交","共同评分五指均值_画宽百分比"])
        writer.writerows([["" if str(x)=="nan" else x for x in row] for row in detail])
if __name__=="__main__":
    evaluate(RUN/sys.argv[1])
