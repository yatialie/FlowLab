"""Sparse capsule samples. Proxies guide the fit, actual mesh intersections are evaluated separately."""
import numpy as np
from take import split,unit,norm
from UI04.solver import ft,arr,torch,rot

def probes(p):
    fractions = np.array([.32,.63,.94,1.36,1.78,2.18,2.54,2.82])
    ix = fractions.astype(int)
    s = (fractions-ix)[:,None]
    return p[...,ix,:]*(1-s)+p[...,ix+1,:]*s

def select(p,valid,exclude=(),cross=False,margin=.7):
    T = len(p)
    pts = probes(p).reshape(T,10,8,3)
    # Slightly broader at the base, tapering towards the pad.
    radius = (np.array([.94,.80,.81,.76,.68]*2)[:,None] *
              np.array([1.03,1.01,.99,.97,.94,.93,.90,.83]))
    choices = []
    safety = .23 if cross else .075  # cm; compensate for angular gaps between samples
    for i,j in zip(*np.triu_indices(10,k=1)):
        if (i//5!=j//5)!=cross:
            continue
        t = np.flatnonzero(valid[:,i//5]&valid[:,j//5])
        if not len(t):
            continue
        a,b = pts[t,i],pts[t,j]
        rr = radius[i,:,None]+radius[j,None,:]+safety
        dist = norm(a[:,:,None,:]-b[:,None,:,:])-rr
        if cross:
            select = dist.min((1,2))<margin
            ti,ai,bi = np.nonzero((dist<margin)&select[:,None,None])
        else:
            # Solve for the nearest point of each probe on the other digit.
            ti,ai = np.nonzero(dist.min(-1)<margin)
            bi = dist[ti,ai].argmin(-1)
        for u,v,w in zip(ti,ai,bi):
            if (t[u],i,j) in exclude:
                continue
            choices.append((t[u],i,v,j,w,rr[v,w]))
    if not choices:
        return None
    t,i,a,j,b,r = np.array(choices).T
    return tuple(z.astype(int) for z in (t,i,a,j,b))+(ft(r),)

def penalty(x,cond):
    if cond is None:
        return 0.
    t,i,a,j,b,r = cond
    d = torch.linalg.vector_norm(x[t,i,a]-x[t,j,b],dim=-1)
    return (r-d).relu().square().sum()

def separate(x,valid):
    p = split(x)
    check = select(p,valid,margin=.5)
    if check is None:
        return x
    origin = p[:,:,:,:1]
    pts = ft(probes(p)-origin)
    fixed = ft(origin)
    u = torch.zeros((len(x),2,5,3),requires_grad=True)
    opt = torch.optim.Adam([u],lr=.084,foreach=False)
    adjacent = ft(valid[:-1]&valid[1:])[...,None,None]
    for it in range(72):
        opt.param_groups[0]["lr"] = .084*(.04+.96*np.cos(it*np.pi/144)**2)
        rot0 = rot(.17*u)
        points = (pts@rot0.transpose(-2,-1)+fixed).reshape(len(x),10,8,3)
        loss = 3.8*penalty(points,check)+.53*u.square().sum()
        loss += 1.55*(torch.diff(u,dim=0).square()*adjacent).sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    output = x.copy()
    updated = origin+(p-origin)@arr(rot(.17*u)).swapaxes(-1,-2)
    output[:,:,1:] = updated.reshape(len(p),2,20,3)
    return output
