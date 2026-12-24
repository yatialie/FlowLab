"""Contact with rigid intra-digit angles. Wrist positions and lengths are invariant."""
import numpy as np
from take import norm, unit, split
from UI04.solver import torch, ft, arr, rot
from UI04.contour import retarget
from UI07.surface_fit import adjust

def place(x,events,preview=False,correction=None,valid=None):
    if not events:
        return x.copy()
    labels = [[e[k] for k in ("t","h","u","k","v")] for e in events]
    t,h,u,k,v = np.asarray(labels,dtype=int).T
    samples = np.unique((t[:,None]+np.arange(-4,5)).clip(0,len(x)-1))
    i = np.searchsorted(samples,t)
    left,right = (i,h,u),(i,k,v)
    p = split(x[samples])
    size = len(p)
    starts = p[:,:,:,0]
    orig = starts-x[samples,:,:1]
    axis = unit(p[:,:,:,-1]-p[:,:,:,-2])
    radius = np.array([.76,.635,.60,.57,.50] if preview else [.83,.71,.70,.67,.57])
    skin = np.array([.385,.25,.125,.025,.29] if preview else [0.]*5)
    pads = p[:,:,:,-1]+(skin-radius)[None,None,:,None]*axis
    gap = np.array([e["gap"] for e in events])*(.82 if preview else 1.)
    normal = unit(axis[left]-axis[right])
    if not preview:
        observed = unit(pads[right]-pads[left])
        use = np.maximum(0.,(observed*normal).sum(-1,keepdims=True))
        normal = unit(normal*(1.-.68*use)+observed*.68*use)
    target = normal*(radius[u]+radius[v]+gap)[:,None]
    if correction is not None:
        target += correction
    root = ft(x[samples,:,:1])
    base = ft(orig)
    arm = ft(pads-starts)
    goal = ft(target)
    prior = ft(pads)
    weight = ft([1. if preview or e["closed"] else .07 for e in events])[:,None]
    cross,adj = None,None
    if preview and valid is not None:
        from separation import select, probes, penalty
        excludes = set()
        for si,h1,u1,h2,u2 in zip(i,h,u,k,v):
            first,second = sorted((h1*5+u1,h2*5+u2))
            excludes.add((si,first,second))
        probe = ft(probes(p)-starts[...,None,:])
        cross = select(p,valid[samples],excludes,True,2.45)
        adj = select(p,valid[samples],excludes,False,.78)
    turn = torch.zeros((size,2,1,3),requires_grad=True)
    swing = torch.zeros((size,2,5,3),requires_grad=True)
    neigh = np.flatnonzero(np.diff(samples)==1)
    def deform():
        A = rot(.085*turn)
        B = A@rot(.23*swing)
        origin = root+(A@base[...,None])[...,0]
        return origin,B,origin+(B@arm[...,None])[...,0]
    opt = torch.optim.Adam([turn,swing],lr=.11,foreach=False)
    for step in range(125):
        if step in (48,86,110):
            opt.param_groups[0]["lr"]*=.38
        O,B,P = deform()
        loss = 58.*(weight*(P[right]-P[left]-goal).square()).sum()
        if cross is not None or adj is not None:
            pts = (O[...,None,:]+probe@B.transpose(-2,-1)).reshape(size,10,8,3)
            loss += 9.2*penalty(pts,cross)+3.1*penalty(pts,adj)
        loss += 1.6*turn.square().sum()+.68*swing.square().sum()
        loss += (.043 if preview else .18)*(P-prior).square().sum()
        for x0 in (turn,swing):
            loss += .92*(x0[neigh+1]-x0[neigh]).square().sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    origin,B,_ = deform()
    updated = arr(origin)[...,None,:]+(p-starts[...,None,:])@arr(B).swapaxes(-1,-2)
    y = x.copy()
    y[samples,:,1:] = updated.reshape(size,2,20,3)
    assert np.isfinite(y).all()
    return y

def ordered(rig):
    return rig["kps"][:,::-1][:,:,np.argsort(np.r_[0,5:21,1:5])]

def preview(x,events,hands,ratio,prepare=None):
    valid = hands["valid"]
    def make(q):
        return retarget(q,valid,hands["obs"],hands["size"],float(hands["focal"]),float(hands["fps"]),hands["risk"])
    rig = make(x*ratio)
    ref = ordered(rig)
    if prepare is not None:
        ref = prepare(ref,valid)
    corr = np.zeros((len(events),3))
    for iteration in range(5):
        fixed = place(ref,events,True,corr,valid if prepare is not None else None)
        rig = make(fixed)
        if events and iteration<4:
            delta,_ = adjust(rig,events,iteration==0)
            corr += delta*.95
    return rig
