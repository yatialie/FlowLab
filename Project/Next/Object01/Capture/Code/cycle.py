"""Offline evidence segmentation, independent of animation frame count or scene labels."""
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from audit import segment
from events import persistent


def nearby(t, mask, width):
    ids=np.flatnonzero(mask)
    if not len(ids):
        return np.zeros(len(mask),bool)
    pos=np.searchsorted(t[ids],t)
    before=np.maximum(pos-1,0)
    after=np.minimum(pos,len(ids)-1)
    return np.minimum(abs(t[ids[before]]-t),abs(t[ids[after]]-t))<=width


def join(t,mask,width,contradiction):
    result=mask.copy()
    for a,b in segment(~mask):
        if a>0 and b+1<len(t) and t[b+1]-t[a-1] <= width and not contradiction[a:b+1].any():
            result[a:b+1]=True
    return result


def filtered_xyz(t,x,bridge=.135,maximum_speed=175.):
    out=x.copy()
    valid=np.isfinite(x).all(axis=1)
    for a,b in segment(~valid):
        if a and b+1<len(t):
            dt=t[b+1]-t[a-1]
            jump=np.linalg.norm(x[b+1]-x[a-1])
            if dt<=bridge and jump<=maximum_speed*dt:
                alpha=(t[a:b+1]-t[a-1])/dt
                out[a:b+1]=x[a-1]+alpha[:,None]*(x[b+1]-x[a-1])
    for a,b in segment(np.isfinite(out).all(axis=1)):
        if b-a<2:
            continue
        clip=median_filter(out[a:b+1],size=(3,1),mode='nearest')
        sigma=.026/np.median(np.diff(t[a:b+1]))
        out[a:b+1]=gaussian_filter1d(clip,sigma,axis=0,mode='nearest')
    return out


def cycle(t,xyz,near,touch,wrap,seen,coherent,observed):
    """Use contact and motion separately. Z denotes up in UE world centimetres.

    observed is the object mask before short-gap filling. False samples can
    carry a prior estimate but cannot independently trigger a support event.
    """
    t=np.asarray(t,dtype=float)
    n=len(t)
    if n<2 or not np.isfinite(t).all() or np.any(np.diff(t)<=0):
        raise ValueError('A monotonic physical clock is required')
    valid=np.isfinite(xyz).all(axis=1)
    observed=observed&valid
    notes=[[] for _ in t]
    dt=np.diff(t)
    speed=np.full(n,np.nan)
    speed[1:]=np.linalg.norm(np.diff(xyz,axis=0),axis=1)/dt
    first=(t-t[0]<.45)&observed
    if first.sum()>=4 and not (near&seen&first).any():
        base=np.median(xyz[first],axis=0)
        jitter=np.median(abs(xyz[first]-base),axis=0)
        if np.linalg.norm(jitter)>.6 or np.ptp(xyz[first,2])>1.9:
            base=None
    else:
        base=None
    delta=xyz-base if base is not None else np.full_like(xyz,np.nan)
    raised=np.zeros(n,bool)
    resting=np.zeros(n,bool)
    if base is not None:
        threshold=max(1.25,6*jitter[2])
        raised=persistent(observed&(delta[:,2]>threshold),t,.066)
        resting=persistent(observed&(np.abs(delta[:,2])<.72*threshold)&(speed<8),t,.099)
    # Positive separation requires a *visible* hand and object, not disappearance.
    separate=persistent(seen & ~touch,t,.066)
    far=persistent(seen & ~near,t,.066)
    current_touch=persistent(touch&seen,t,.033)
    # No evidence of contact is not positive evidence of its loss. Allow
    # a short occlusion only between two independently compatible samples.
    grip=join(t,wrap&current_touch,.167,far|(~valid&~seen))
    grip=persistent(grip,t,.066)
    contact=join(t,current_touch,.167,far)
    phase=np.where(seen,0,-1)
    phase[contact]=1
    weight=np.where(contact,.20,0.)
    inferred=contact&~current_touch
    for a,b in segment(near&seen):
        if not a or not seen[a-1]:
            notes[a].append('near_at_first_observation')
        elif not contact[a-1]:
            notes[a].append('approach')
    for a,b in segment(contact):
        notes[a].append('touch_candidate' if a and seen[a-1] else 'contact_at_first_observation')
        subset=np.flatnonzero(grip[a:b+1])+a
        if not len(subset):
            continue
        start=int(subset[0])
        confirm=start if not start else min(b,int(np.searchsorted(t,t[start]+.066)))
        notes[confirm].append('stable_grip_candidate' if a and seen[a-1] else 'hold_after_gap' if a else 'hold_at_first_observation')
        if a<confirm:
            weight[a:confirm]=np.linspace(.15,1.,confirm-a,endpoint=False)
        end=int(subset[-1])
        phase[confirm:end+1]=2
        weight[confirm:end+1]=1.
        inferred[confirm:end+1]|=~(wrap&seen)[confirm:end+1]
        # An initial visible stable support and joint motion are both needed
        # for pickup. Do not create a release just because one view is lost.
        # The object can start moving before its fingers become unoccluded.
        # Borrow only recent, observed support during the same approach.
        pre=(t<t[a])&(t>=t[a]-.36)
        was_down=bool((pre&resting&near&seen).any())
        if was_down:
            last=np.flatnonzero(pre&resting&near&seen)[-1]
            was_down=bool(valid[last:a].all() and not far[last:a].any())
        lifted=False
        for i in range(a,end+1):
            if resting[i]:
                if lifted and current_touch[i]:
                    notes[i].append('set_down_candidate')
                    lifted=False
                was_down=True
            if (i>=confirm and was_down and raised[i] and coherent[i]
                    and current_touch[i] and not lifted):
                notes[i].append('lift_candidate')
                lifted=True
                was_down=False
        k=b+1
        if k<n and separate[k] and (not lifted or resting[k]):
            notes[k].append('release_candidate')
            phase[end+1:k+1]=3
            weight[end+1:k+1]=np.linspace(1.,0.,k-end+1)[1:]
            l=k
            while l<n and separate[l] and not far[l]:
                l+=1
            phase[k:l]=3
            if l<n and far[l]:
                notes[l].append('withdraw_candidate')
                stop=l
                while stop<n and far[stop]:
                    stop+=1
                phase[l:stop]=4
        elif k<n and not seen[k]:
            notes[k].append('tracking_lost')
    return dict(phase=phase,grip=weight,inferred=inferred,notes=notes,delta=delta,
                raised=raised,resting=resting,speed=speed,base=base)
