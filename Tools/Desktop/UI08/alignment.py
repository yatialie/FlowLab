"""Optional clock check for CPU detections; no training labels or fixed clip offsets."""
import numpy as np
from scipy.signal import correlate
from UI06.sync import descriptors,ref_grid,synchronize,UnsupportedPair,nearest,need

def align(a,b):
    try:
        return synchronize(a["time"],a,b["time"],b)
    except UnsupportedPair:
        # A distinct initial gesture can survive a noisy second half. Require confirmation
        # on both sides over the full clip before extending its constant time offset.
        ta,tb=a["time"],b["time"]
        need(min(ta[-1],tb[-1])>=5,"动作时长不足")
        def prefix(x):
            count=np.searchsorted(x["time"],x["time"][-1]/2)
            return {k:x[k][:count] for k in ("time","obs","x","q")}
        u,v=prefix(a),prefix(b)
        _,_,fit=synchronize(u["time"],u,v["time"],v)
        need(abs(fit["rate"]-1)<.0001,"校时漂移")
        x,ma=ref_grid(ta,*descriptors(a),30)
        y,mb=ref_grid(tb,*descriptors(b),30)
        lags=(np.arange(len(x)+len(y)-1)-len(x)+1)/30
        for side in (0,1):
            s,t=ma[:,side].astype(float),mb[:,side].astype(float)
            p=x.reshape(len(x),2,-1)[:,side]
            q=y.reshape(len(y),2,-1)[:,side]
            overlap=correlate(t,s)
            numer=sum(correlate(i,j) for i,j in zip(q.T,p.T))
            denom=correlate(t,(p*p).sum(1))*correlate((q*q).sum(1),s)
            score=numer/np.sqrt(denom.clip(1.e-6))
            score[overlap<max(60,.60*overlap.max())]=-1
            peak=int(score.argmax())
            need(abs(lags[peak]-fit["offset"])<.10 and score[peak]>.35 and
                 score[peak]-np.max(score[abs(lags-lags[peak])>.38])>.08,"左右手校时证据不足")
        time=ta+fit["offset"]
        match=nearest(tb,time)
        shared=(time>=0)&(time<=tb[-1])&(abs(tb[match]-time)<.065)
        need(shared.sum()>=60,"匹配帧数不足")
        return match,shared,dict(fit,pairs=int(shared.sum()),method="prefix+bilateral")
