"""Sensitivity to time window and per-camera baseline sanity checks, never used by inference."""
import numpy as np
from contextlib import redirect_stdout
from take import RUN,SIX,dump,load,read,norm
from shape import calibrate
from metrics import Measure
from assess import project,center

def main():
    take=read()
    a,b,m,f,d,aux,old,events,focal=take
    n=len(a["x"])
    blocks=[]
    with (RUN/"split.txt").open("w",encoding="utf8") as log, redirect_stdout(log):
        for subset in np.array_split(np.arange(n),2):
            base,lengths=calibrate(a,b,m,f,d,None,np.isin(np.arange(n),subset),stereo=(aux,focal))
            blocks.append(lengths)
    per_finger=np.array(blocks).sum(-1)*10
    result=dict(chainsMm=per_finger.tolist(),deltaMm=abs(per_finger[1]-per_finger[0]).tolist())
    measure=Measure(take)
    for key in ["mono","fusion"]:
        p=load(SIX/(key+".npz"))["camera"]
        result[key]=float(measure.errors(p)[0][measure.good][:,4::4].mean())
    for view,key,camera,reference in [("A","A/fit",d["K"],measure.g[0]),("B","B/fit",aux["K"],measure.g[1])]:
        points=project(load(SIX/(key+".npz"))["xyz"],camera)
        if view=="B":
            points=points[m["aux_id"]]
        diff=norm((points-center(points))-(reference-center(reference)))[measure.good][:,4::4]
        result[view]=dict(meanPx=float(diff.mean()),medianP90=np.percentile(diff,[50,90]).tolist())
    dump(RUN/"sensitivity.json",result)
    print("Median lengths by half, maximum discrepancy mm",round(float(np.max(result["deltaMm"])),2))
if __name__=="__main__":
    main()
