"""Independent span check on near-straight fingers. Only used while building a profile."""
import numpy as np
from take import norm, unit, split
from UI06.registration import PALM, rotate

def stereo(p,a,b,m,aux,focal):
    # The palms have a common translation bias. Fit relative rays around the measured palm.
    j = m["aux_id"]
    center = p[:,:,PALM].mean(2,keepdims=True)
    ua = a["rays"]
    uv = b["uv"][j]
    ub = rotate(unit(np.concatenate([(uv-aux["K"][0,:2,2])/focal,np.ones_like(uv[...,:1])],-1)),
                m["rot"].transpose(0,2,1))
    H = .00001*np.eye(3)
    g = 0.
    rays = []
    for ray,base in [(ua,center),(ub,center-m["center"][:,None,None])]:
        v = unit(ray-ray[:,:,PALM].mean(2,keepdims=True)+unit(base))
        M = np.eye(3)-v[...,None]*v[...,None,:]
        H = H+M
        g = g-M@base[...,None]
        rays.append((v,base))
    q = np.linalg.solve(H,g)[...,0]
    error = np.maximum.reduce([norm(np.cross(q+o,r)) for r,o in rays])
    return q,error,norm(np.cross(ua,ub))

def spans(p,sel,a,b,m,aux,focal):
    j = m["aux_id"]
    q,err,angle = stereo(p,a,b,m,aux,focal)
    distances = norm(q[:,:,4::4]-q[:,:,1::4])
    support = np.minimum(a["weights"],b["weights"][j])
    points = (support>.30)&(err<1.0)&(angle>.23)
    direct = sel & m["common"][:,None] & m["eligible"] & (abs(m["dt"])[:,None]<.02)
    ok = direct[...,None] & points[:,:,1::4] & points[:,:,4::4]
    for v in (p,q):
        # Total chord is a useful lower bound on chain length only in extension.
        chord = norm(v[:,:,4::4]-v[:,:,1::4])
        ratio = chord/norm(np.diff(split(v),axis=3)).sum(-1).clip(1)
        ok &= ratio>.94
    return distances,ok
