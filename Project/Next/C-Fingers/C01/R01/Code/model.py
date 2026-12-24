"""Fixed-shape inverse kinematics. All points in optical cm, thumb first, L then R."""
import numpy as np
from take import norm, unit, basis, split
from UI06.registration import rotate, project, spread, PALM
from UI04.solver import torch, ft, arr, robust, rot

def dot(a,b):
    return (a*b).sum(-1,keepdim=True)

def second_view(aux,b,m,f,focal):
    j = m["aux_id"]
    R = m["rot"]
    c = m["center"][:,None,None]
    K = aux["K"][0,:2,2]
    pred = project(rotate(f["camera"]-c,R),focal,K)
    uv = b["uv"][j]
    scale = (spread(pred[:,:,PALM])/spread(uv[:,:,PALM])).clip(.79,1.25)
    uv = pred[:,:,PALM].mean(2,keepdims=True)+(uv-uv[:,:,PALM].mean(2,keepdims=True))*scale[...,None,None]
    rays = unit(np.concatenate(((uv-K)/focal,np.ones_like(uv[...,:1])),axis=-1))
    rays = rotate(rays,R.transpose(0,2,1))
    wb = b["weights"][j]*((m["eligible"]|m["resumed"]|f["secondary"]) & m["common"][:,None])[...,None]
    delta = f["camera"]-c
    wb /= 1+(norm(delta-(delta*rays).sum(-1,keepdims=True)*rays)/4.2)**4
    return rays,wb,c

def fk_setup(local):
    # Thumb opposes across the palm. The long fingers curl towards -X.
    axes = np.zeros((5,3))
    axes[0,0] = -1
    axes[1:,2] = 1
    i,j,k = np.moveaxis(local,3,0)
    tangent = unit(np.cross(axes,i))
    side = np.cross(i,tangent)
    proj = lambda x,y: (x*y).sum(-1)
    alpha = np.arctan2(proj(j,tangent),proj(j,i))
    beta = np.arcsin(proj(j,side).clip(-1,1))
    swung = unit(np.cross(side,j))
    gamma = np.arctan2(proj(k,swung),proj(k,j))
    return ft(axes),ft(i),ft(tangent),ft(side),ft(alpha[...,None]),ft(beta[...,None]),ft(gamma[...,None])

def normal(x):
    return torch.nn.functional.normalize(x,dim=-1,eps=1.e-6)

def arc(a,b,z):
    return a*z.cos()+b*z.sin()

def boundary(z,lo,hi):
    return (lo-z).relu().square()+(z-hi).relu().square()

def solve(a,b,m,f,aux,focal,shape,*,hinges=True,steps=115):
    x = f["camera"]
    valid = f["valid"]
    n = len(x)
    fw = basis(x)
    obs = a["x"]
    fa = basis(obs)
    dirs = unit(np.diff(split((obs-obs[:,:,:1])@fa),axis=3))
    fallback = unit(np.diff(split((x-x[:,:,:1])@fw),axis=3))
    direct = valid & ~f["secondary"]
    dirs = np.where(direct[...,None,None,None],dirs,fallback)
    axes,i0,t0,s0,m0,l0,d0 = fk_setup(dirs)
    roots,lens = map(ft,shape)
    palm = ft(fw)
    root = ft(x[:,:,:1])
    ra = ft(a["rays"])
    wa = ft(a["weights"]*direct[...,None])
    if m is None:
        rb,wb,cb = ra,torch.zeros_like(wa),ft(np.zeros((n,1,1,3)))
    else:
        rb,wb,cb = map(ft,second_view(aux,b,m,f,focal))
    v = ft(valid)
    pair = v[1:]*v[:-1]
    trip = pair[1:]*pair[:-1]
    qa = ft(direct)
    dr = ft(dirs)
    obs_target = ft((obs-obs[:,:,:1])@fa)
    base = torch.zeros((n,2,3),requires_grad=True)
    u = torch.zeros((n,2,5,6),requires_grad=True)
    anchor = ft([.62,.87,1.19,2.3]).reshape(1,1,1,4)
    thumb = ft([1.,0,0,0,0]).reshape(1,1,5,1)
    K = [1.,.8,.72,.65,.56]
    spread_min = ft([K[i]+K[i+1] for i in range(4)])[:,None]

    def decode():
        frame = rot(base*.2)@palm
        if hinges:
            # Swing of each metacarpal (thumb) or proximal phalanx (long fingers).
            du,dv,twist,flex,lateral,distal = u.split(1,dim=-1)
            i = normal(i0 + .38*(t0*du+s0*dv))
            # Opposing the thumb changes the hinge orientation. Small twist remains free.
            plane = normal(torch.linalg.cross(axes.expand_as(i),i))
            roll = (.32*twist+.36*(i[...,1:2]-.62))*thumb + .20*twist*(1-thumb)
            bend = arc(plane,torch.linalg.cross(i,plane),roll)
            trans = torch.linalg.cross(i,bend)
            mcp_or_pip = m0+.34*flex
            lat = l0*(.72*thumb+.24) + (.20*thumb+.082)*lateral
            ip = d0+.37*distal
            j = arc(arc(i,bend,mcp_or_pip),trans,lat)
            # Transport the flexion plane down the chain, do not let the tip swivel freely.
            tangent = arc(bend,-i,mcp_or_pip)
            k = arc(j,tangent,ip)
            rays = torch.stack((i,j,k),dim=3)
            limits = (boundary(mcp_or_pip,-.17,1.93-.98*thumb)*25 +
                      boundary(ip,-.22,1.39)*26 + boundary(lat,-.19-.24*thumb,.19+.24*thumb)*15 +
                      boundary(roll,-.39-.34*thumb,.39+.34*thumb)*10)
            limits = limits + (1-thumb)*(.63*(ip-.55*mcp_or_pip).square()+3.0*lat.square()+
                              12*boundary(i[...,2:],-.56,.56)+8*boundary(i[...,0:1],-1.,.42))
            limits = limits + thumb*(1.8*lat.square()+2.4*boundary(i[...,0:1],-.88,.22)+
                                     1.55*boundary(mcp_or_pip,-.09,.61)+1.65*boundary(ip,-.12,1.16))
            cost = (limits*v[...,None,None]).sum()
        else:
            # Ablation: exactly the same initialization, observations, wrist and shape.
            rays = normal(dr+.37*(u[...,:3,None]*t0[:,:,:,None]+u[...,3:,None]*s0[:,:,:,None]))
            cost = 0.
        start = roots[None,:,:,None].expand(n,-1,-1,-1,-1)
        local = torch.cat((start,start+(rays*lens[...,None]).cumsum(3)),dim=3)
        key = local.reshape(n,2,20,3)@frame.transpose(-2,-1)+root
        return key,local,rays,frame,cost

    def cost():
        key,local,rays,F,loss = decode()
        def miss(y,r,w):
            r = r[:,:,1:]
            dv = y-dot(y,r)*r
            return ((robust(dv,.91)*w[:,:,1:]).reshape(n,2,5,4)*anchor).sum()
        loss += 2.1*miss(key,ra,wa) + 1.37*miss(key-cb,rb,wb)
        loss += .33*(robust(local.reshape(n,2,20,3)-obs_target[:,:,1:],1.8)*wa[:,:,1:]).sum()
        loss += (robust(rays-dr,.53)*(.95*qa+.35*v)[...,None,None]).sum()
        loss += .063*base.square().sum()+.025*u.square().sum()
        # Joints of neighbouring fingers should not collapse. Additional surface checks on target mesh.
        dif = local[:,:,1:,1:]-local[:,:,:-1,1:]
        sep = torch.linalg.vector_norm(dif,dim=-1)
        loss += 1.6*((spread_min-sep).relu().square()*v[...,None,None]).sum()
        for value,k1,k2,cut in [(F,.81,7.,.34),(rays,.51,3.1,.5),(local[:,:,:,-1],.018,.28,1.5)]:
            change = torch.diff(value.flatten(2),dim=0)
            loss += k1*(robust(change,cut)*pair).sum()
            loss += k2*(robust(torch.diff(change,dim=0),cut)*trip).sum()
        return loss

    optimizer = torch.optim.Adam([base,u],lr=.103,foreach=False)
    for it in range(steps):
        optimizer.param_groups[0]["lr"] = .103*(.025+.975*np.cos(np.pi*.5*it/steps)**2)
        optimizer.zero_grad(set_to_none=True)
        energy = cost()
        energy.backward()
        optimizer.step()
    y = np.concatenate([x[:,:,:1],arr(decode()[0])],axis=2)
    assert np.isfinite(y).all()
    print("IK",steps,round(float(energy.detach()),1),flush=True)
    return y
