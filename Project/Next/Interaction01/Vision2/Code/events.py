"""Observable hand/object proximity, coherent motion and conservative offline phases."""
import cv2
import numpy as np


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int))).reshape(-1,2)


def proximity(v,track,h):
    n=v['n']
    dist=np.full(n,np.nan)
    touch=np.zeros(n)
    coherent=np.zeros(n,bool)
    offset=np.full((n,2),np.nan)
    center=np.full((n,2),np.nan)
    scale=np.full(n,np.nan)
    for i,t in enumerate(track):
        if not t or not v['obs'][i,h] or t.get('flow'):
            continue
        uv=v['uv'][i,h]
        extent=np.linalg.norm(t['size'])
        fore=uv[1:].reshape(5,4,2)[:,1:]
        hull=t['hull'].astype('f')
        gaps=np.array([max(0.,-cv2.pointPolygonTest(hull,tuple(map(float,p)),True))
                       for p in fore.reshape(-1,2)]).reshape(5,3)
        fingers=gaps.min(1)/extent
        dist[i]=np.min(fingers)
        confidence=np.nan_to_num(v['touch'][i,h])
        touch[i]=confidence if (fingers<.09).sum()>=2 else 0.
        offset[i]=np.mean(uv[[0,5,9,13,17]],axis=0)-t['center']
        center[i],scale[i]=t['center'],extent
    step=max(1,round(.1*v['fps']))
    corrected=center[:-step].copy()
    background=np.zeros(len(corrected),bool)
    for i,p in enumerate(corrected):
        k=track[i+1:i+step+1]
        if all(t is not None and t.get('background') is not None for t in k):
            for r in k:
                p[:]=r['background'][:,:2]@p+r['background'][:,2]
            background[i]=True
    motion=np.linalg.norm(center[step:]-corrected,axis=-1)
    diff=np.linalg.norm(offset[step:]-offset[:-step],axis=-1)
    moving=(motion>np.where(background,.035,.07)*scale[step:])&(diff<.7*motion+.04*scale[step:])
    coherent[step:]|=moving
    coherent[:-step]|=moving
    return dist,touch,coherent


def surface_gap(hand,prop,rot,size,shape):
    p=(hand[:,1:]-prop[:,None,:])@rot
    if shape=='cylinder':
        gap=np.stack((
            np.linalg.norm(p[:,:,:2],axis=-1)-size[0]*.5,abs(p[:,:,2])-size[2]*.5),axis=-1)
    else:
        gap=abs(p)-size*.5
    outside=np.linalg.norm(np.maximum(gap,0),axis=-1)
    sdf=outside+np.minimum(np.max(gap,axis=-1),0.)
    return np.min(abs(sdf.reshape(-1,5,4)[:,:,1:]),axis=-1)


def sliding_contact(hand,prop,rot,size,fps):
    # Large changes of local wrist position during a turn are evidence
    # against rigid attachment, even when fingertips remain close.
    wrist=((hand[:,0]-prop)[:,None,:]@rot)[:,0]
    step=max(1,round(.11*fps))
    drift=np.linalg.norm(wrist[step:]-wrist[:-step],axis=1)
    change=np.linalg.norm(rot[step:]-rot[:-step],axis=(1,2))
    sliding=(drift>max(4.,.16*np.linalg.norm(size)))&(change>.62)
    weak=np.zeros(len(prop),bool)
    for a,b in runs(sliding):
        weak[a:b+step]=True
    return weak


def classify(views,tracks,h,hand,prop,rot,size,shape):
    fps=views[0]['fps']
    d,t,c=map(np.array,zip(*(proximity(v,k,h) for v,k in zip(views,tracks))))
    seen=np.isfinite(d)
    valid=seen.any(0)
    close=valid&np.all((d<.12)|~seen,axis=0)
    gap=surface_gap(hand,prop,rot,size,shape)
    coherent=c.any(0)
    pressure=t.max(0)
    stable=np.zeros(len(prop),bool)
    if len(views)==2:
        close&=np.min(gap,axis=-1)<4.5
        direct=np.all(seen,axis=0)&((gap<2.7).sum(-1)>=2)&close
        # Depth and motion jointly support gripping even when the RGB hand
        # network does not assign a high contact probability.
        stable=direct&(pressure>.85)&((gap<2.7).sum(-1)>=3)
        pressure=np.maximum(pressure,np.where(direct,.76,0.))
    contact=close&(pressure>.4)
    evidence=contact&((pressure>.72)|coherent)
    phase=np.where(valid,0,-1)
    phase[contact]=1
    weak=sliding_contact(hand,prop,rot,size,fps)
    # A short gap is bridged only between consistent contacts, never over a
    # contradictory observation or when the hand or prop itself is missing.
    available=np.isfinite(hand[:,0,0])&np.isfinite(prop[:,0])
    far=valid&~close
    hold=evidence.copy()
    for a,b in runs(~hold):
        if a and b<len(hold) and (b-a)/fps<.15 and available[a:b].all() and not far[a:b].any():
            hold[a:b]=True
    # Adjacent contacts on the two sides of a supported turn can establish
    # context for one another. Never assign grip to the ambiguous interval.
    context=hold.copy()
    for a,b in runs(weak):
        if a and b<len(hold) and hold[a-1] and hold[b] and available[a:b].all():
            context[a:b]=True
    for a,b in runs(context):
        if evidence[a:b].sum()<max(3,.10*fps):
            continue
        # A stationary interval between motion segments may have negligible
        # optical flow. Require sustained pressure, multi-finger geometry,
        # a preceding or following moving contact and a stable local wrist.
        sustained=False
        if len(views)==2 and stable[a:b].mean()>.65 and (evidence&coherent).any():
            wrist=((hand[a:b,0]-prop[a:b])[:,None,:]@rot[a:b])[:,0]
            spread=np.linalg.norm(wrist-np.nanmedian(wrist,axis=0),axis=1)
            sustained=np.nanmedian(spread)<2.5 and (coherent[a:b].any() or
                         weak[max(0,a-1):min(len(prop),b+1)].any())
        if not (sustained or coherent[a:b].sum()>=max(2,.04*fps) or
                (a==0 and contact[a:b].mean()>.8 and pressure[a:b].mean()>.80)):
            continue
        phase[a:b][hold[a:b]&~weak[a:b]]=2
        # Only label release after an observed separation.
        end=min(len(hold),b+max(2,round(.32*fps)))
        left=np.flatnonzero(far[b:end])
        if (len(left)>=2 and available[b:b+left[1]+1].all() and valid[b:b+left[1]+1].all()
                and not hold[b:b+left[1]+1].any() and not weak[b-1:b+left[1]+1].any()):
            phase[b]=3
            phase[b+1:b+left[1]+1]=4
    phase[~available]=-1
    return phase,dict(direct=int(valid.sum()),holding=runs(phase==2).tolist(),
                      unknown=runs(phase==-1).tolist(),coherent=int(coherent.sum()),
                      slip_windows=runs(weak).tolist(),release=np.flatnonzero(phase==3).tolist())
