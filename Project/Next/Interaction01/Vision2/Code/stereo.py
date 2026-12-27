"""Calibrated joint silhouette fit for boxes and circular cylinders."""
import itertools
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


def vertices(size,shape):
    if shape=='box':
        return np.array(list(itertools.product((-.5,.5),repeat=3)))*size
    t=np.arange(32)*(np.pi/16)
    return np.array([[np.cos(a),np.sin(a),z] for a in t for z in (-1.,1.)])*size*.5


def directions(hull):
    # Long hull edges add actual support planes, alongside uniformly
    # spaced planes that do not depend on corner correspondence.
    edge=np.roll(hull,-1,axis=0)-hull
    n=np.linalg.norm(edge,axis=1)
    selected=np.argsort(-n)[:6]
    good=selected[n[selected]>.13*np.linalg.norm(np.ptp(hull,axis=0))]
    perp=edge[good,::-1]*[1.,-1.]/n[good,None]
    angles=np.arange(16)*(np.pi/8)
    return np.row_stack((np.c_[np.cos(angles),np.sin(angles)],perp,-perp))


def measurements(views,rows):
    blocks=[]
    for v,r in zip(views,rows):
        if r is None:
            continue
        dirs=directions(r['hull'])
        limits=(r['hull']@dirs.T).max(axis=0)
        radius=np.linalg.norm(r['size'])
        noise=max(1.,.014*radius)
        if r['edge'] or r.get('flow'):
            noise*=2.8
        blocks.append((v,dirs,limits,radius,noise))
    return blocks


def residuals(blocks,points):
    result=[]
    for v,dirs,limits,radius,noise in blocks:
        p=(points-v['T'])@v['R']
        uv=p[:,1:]*[v['F'],-v['F']]/p[:,:1].clip(min=1.e-3)+v['size']*.5
        result.append((uv@dirs.T).max(axis=0)-limits)
    return result


def canonical(rot,prior,shape):
    if shape=='box':
        # Every cuboid has four equivalent sign conventions. Choose the
        # solution requiring the smallest change from the preceding pose.
        vals=np.diag(prior.T@rot)
        signs=np.array([[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]])
        return rot*signs[(signs@vals).argmax()]
    axis=rot[:,2]
    if axis@prior[:,2]<0:
        axis=-axis
    tangent=prior[:,0]-(prior[:,0]@axis)*axis
    if np.linalg.norm(tangent)<1.e-4:
        tangent=np.cross(prior[:,1],axis)
    tangent/=np.linalg.norm(tangent)
    return np.stack((tangent,np.cross(axis,tangent),axis),axis=1)


def initial_rotations(shape):
    # Deterministic coarse orientations, ranked by both projected outlines.
    angles=np.arange(6)*np.pi/6
    for axis in ('x','y','z'):
        for angle in angles:
            yield Rotation.from_euler(axis,angle).as_matrix()
    if shape=='box':
        for k in (0,1):
            for angle in angles:
                yield Rotation.from_euler('xz' if k else 'yz',[np.pi*.5,angle]).as_matrix()


def fit(blocks,model,center,orientation,predicted,previous,shape,span,initial):
    def decode(x):
        return center+span*x[:3],Rotation.from_rotvec(x[3:]).as_matrix()@orientation
    def fun(x):
        p,m=decode(x)
        d=residuals(blocks,model@m.T+p)
        out=[r/b[4] for r,b in zip(d,blocks)]
        if not initial:
            # Weak temporal terms fix underconstrained motion, not outlier views.
            penalty=2. if len(blocks)==1 else 1.
            out.append((p-predicted)*penalty/(span*.16))
            out.append((m-previous).ravel()*penalty*1.5)
        return np.concatenate(out)
    sol=least_squares(fun,np.zeros(6),loss='soft_l1',f_scale=1.8,max_nfev=24 if initial else 14,
                      ftol=1.e-4,gtol=1.e-4,xtol=1.e-4)
    p,m=decode(sol.x)
    m=canonical(m,previous,shape)
    d=residuals(blocks,model@m.T+p)
    errors=[float(np.sqrt(np.mean((r/b[3])**2))) for r,b in zip(d,blocks)]
    return p,m,errors,float(sol.cost)


def stereo_prop(views,tracks,size,shape):
    from geometry import triangulate,ray
    n=views[0]['n']
    fps=views[0]['fps']
    model=vertices(size,shape)
    span=float(np.linalg.norm(size))
    world=np.full((n,3),np.nan)
    matrices=np.full((n,3,3),np.nan)
    measured=np.zeros(n,bool)
    history=[]
    last=None
    velocity=np.zeros(3)
    spin=np.zeros(3)
    for i,rows in enumerate(zip(*tracks)):
        blocks=measurements(views,rows)
        elapsed=i-last if last is not None else i+1
        fresh=last is None or elapsed/fps>.35
        prior=np.eye(3) if fresh else matrices[last]
        predicted=None if fresh else world[last]+velocity*min(elapsed,3)
        orient=prior if fresh else Rotation.from_rotvec(spin*min(elapsed,2)).as_matrix()@prior
        info={'views':len(blocks),'direct_center':False}
        history.append(info)
        if not blocks:
            info['rejection']='no silhouette'
            continue
        if shape=='cylinder' and all(r and 'axis' in r for r in rows):
            from slender import axis_fit
            axial=axis_fit(views,rows,size,prior)
            if axial is not None:
                p,m,errors,coverage=axial
                depth_jump=np.linalg.norm(p-predicted) if not fresh else 0.
                if depth_jump<.55*span:
                    info.update(axis_excess_diameters=errors,axis_length_ratio=coverage,
                                direct_center=True,depth_innovation_cm=float(depth_jump))
                    world[i],matrices[i]=p,m
                    measured[i]=.83<=coverage<=1.17 and max(errors)<.7
                    velocity=np.zeros(3) if fresh else .5*(p-world[last])/elapsed+.5*velocity
                    spin=np.zeros(3)
                    last=i
                    continue
        center=None
        if len(blocks)==2:
            centers=[r['center'] for r in rows]
            point,ok=triangulate(views,*centers,.22*min(b[3] for b in blocks))
            if ok:
                center=point
                info['direct_center']=True
        if center is None:
            if fresh or elapsed/fps>.16:
                info['rejection']='no recent calibrated anchor'
                continue
            j=next(j for j,r in enumerate(rows) if r)
            v=views[j]
            u=ray(v,rows[j]['center'])
            center=v['T']+u*((predicted-v['T'])@u)/(u@u)
        def cost(m):
            errs=residuals(blocks,model@m.T+center)
            return np.mean([np.mean(np.abs(r))/b[3] for b,r in zip(blocks,errs)])
        if fresh:
            seeds=sorted(initial_rotations(shape),key=cost)[:5]
        else:
            seeds=[orient]
        fits=[fit(blocks,model,center,m,predicted,prior,shape,span,fresh) for m in seeds]
        if not fresh and max(fits[0][2])>.065 and len(blocks)==2:
            for seed in sorted(initial_rotations(shape),key=cost)[:3]:
                fits.append(fit(blocks,model,center,canonical(seed,prior,shape),predicted,prior,shape,span,False))
        p,m,err,_=min(fits,key=lambda v:v[-1])
        points=model@m.T+p
        if any(np.min(((points-v['T'])@v['R'])[:,0])<=0 for v in views):
            info['rejection']='behind camera'
            continue
        info['silhouette_relative_rms']=err
        info['center_correction_cm']=float(np.linalg.norm(p-center))
        if max(err)>.115 or (fresh and max(err)>.075):
            info['rejection']='inconsistent projected shape'
            continue
        # Reject depth jumps instead of smoothing them into a plausible path.
        if not fresh:
            step=np.linalg.norm(p-world[last])
            speed=step*fps/elapsed
            depth=abs(float((p-predicted)@views[0]['R'][:,0]))
            delta=Rotation.from_matrix(m@prior.T).as_rotvec()
            omega=np.linalg.norm(delta)*fps/elapsed
            info.update(speed_cm_s=float(speed),depth_innovation_cm=depth,
                        angular_speed_deg_s=float(np.rad2deg(omega)))
            if (speed>500. and step>.18*span) or depth>span*(.33+.09*elapsed) or omega>27.:
                info['rejection']='depth or rotation discontinuity'
                continue
            still=speed<4. and omega<.16
            info['stationary_candidate']=bool(still)
            if still:
                p=.45*p+.55*world[last]
                m=Rotation.from_rotvec(delta*.45).as_matrix()@prior
            velocity=.58*(p-world[last])/elapsed+.42*velocity
            spin=.58*delta/elapsed+.42*spin
        else:
            velocity=np.zeros(3)
            spin=np.zeros(3)
        measured[i]=(info['direct_center'] and max(err)<.045 and
                     all(not (r['edge'] or r.get('flow')) for r in rows))
        world[i],matrices[i]=p,m
        last=i
    return world,matrices,measured,history
