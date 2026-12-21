"""End-effector pass on *baked* MMR channels for UE Manny. World coordinates in Blender metres."""
from mathutils import Vector, Quaternion
import numpy as np


def calibrate(session):
    # The hip translation of normalized SMPL-H FBX is not in the same floor
    # frame as the bind pose. Only adjust the session origin, never the FBX.
    rest_z=[(session.src.matrix_world@session.src.data.bones[session.map['foot_fk.'+s]].head_local).z for s in 'LR']
    dz=float(np.mean(session.cache['floors'])-np.mean(rest_z))
    session.source_rest.z+=dz
    return dz


def ranges(mask):
    return np.flatnonzero(np.diff(np.pad(mask.astype('i'),1))).reshape(-1,2)

def average_rotation(rotations):
    # Principal quaternion, invariant to the sign choice of each input.
    a=np.asarray([list(q) for q in rotations])
    v=np.linalg.eigh(a.T@a)[1][:,-1]
    return Quaternion(v.tolist()).normalized()

def support(session, src_npz, frames):
    # FlowHMR stores probabilities for transitions. Require both heel and toe
    # stationary AND independent low/slow MMR samples. No temporal labels.
    with np.load(src_npz,allow_pickle=False) as f:
        prob=f['foot_contacts'] if 'foot_contacts' in f else None
    measured=np.zeros((frames,2),bool)
    for j,a,b in session.cache['segments']:measured[a:b,j]=True
    if prob is None:return measured
    assert len(prob)==frames and prob.shape[1]==4
    stable=np.all(prob[:-1].reshape(-1,2,2)>.5,axis=-1)
    source=np.asarray(session.cache['positions'])
    speed=np.linalg.norm(np.diff(source,axis=0),axis=-1)
    stable &= speed < .035
    mask=np.zeros_like(measured)
    for j in (0,1):
        for a,b in ranges(stable[:,j]):
            if b-a>=3 and measured[a:b+1,j].mean()>=.45:
                mask[a:b+1,j]=True
    return mask


def correct(poses,session,src_npz,geom):
    # Keep plugin heading, hand pairing, finger calibration, leg scale and
    # initial support solution. Correct residual ankle drift on flat supports.
    n=len(poses)
    full=support(session,src_npz,n)
    segments=[]
    sides=[]
    for j,s in enumerate('LR'):
        key='foot_'+s.lower()
        qs=[p[key].to_quaternion() for p in poses]
        xy=np.array([list(p[key].translation)[:2] for p in poses])
        correction=np.zeros((n,2))
        weights=np.zeros(n)
        foot=qs.copy()
        for a,b in ranges(full[:,j]):
            if b-a<4:continue
            # Preserve genuine pivots. Quaternion sign flips are not turns.
            q=average_rotation(qs[a:b])
            excursion=max(2*float(np.arccos(np.clip(abs(q.dot(r)),0.,1.))) for r in qs[a:b])
            weight=float(np.clip((.55-excursion)/.35,0.,1.))
            pivot=np.median(xy[a:b],axis=0)
            offset=pivot-xy[a:b]
            distance=float(np.linalg.norm(offset,axis=1).max())
            factor=min(1.,.06/max(distance,1.e-7))
            if distance>.125:continue
            segments.append(dict(side=s,start=int(a),endExclusive=int(b),maxShiftCm=distance*factor*100,orientationBlend=weight))
            for k in range(max(0,a-4),min(n,b+4)):
                idx=min(max(k,a),b-1)
                f=1-abs(idx-k)/5
                f=f*f*(3-2*f)
                if f<=weights[k] or (idx!=k and full[k,j]):continue
                weights[k]=f
                correction[k]=offset[idx-a]*f*factor
                rot=q@qs[idx].inverted()
                if rot.w<0:rot.negate()
                foot[k]=Quaternion().slerp(rot,weight*f)@qs[k]
        sides.append((key,s,foot,xy+correction,weights))

    drops=[];residual=[];frames=[]
    for i,pose in enumerate(poses):
        goals=[];drop=0.
        for key,s,q,xy,w in sides:
            thigh='thigh_'+s.lower();calf='calf_'+s.lower()
            hip=pose[thigh].translation;ankle=pose[key].translation
            sole=session.sole[s]
            before=float((sole@np.asarray(pose[key].to_quaternion().to_matrix()).T)[:,2].min())
            after=float((sole@np.asarray(q[i].to_matrix()).T)[:,2].min())
            # Bring a measured supporting sole to z=0. Preserve vertical motion
            # outside support including heel lift and flight.
            clearance=max(0.,ankle.z+before)*(1-w[i])
            goal=Vector((xy[i,0],xy[i,1],clearance-after))
            upper=(pose[calf].translation-hip).length
            lower=(ankle-pose[calf].translation).length
            radius=(upper+lower)*.9996
            horizontal=(goal.xy-hip.xy).length
            if horizontal<radius:
                drop=min(drop,goal.z+(radius**2-horizontal**2)**.5-hip.z)
            goals.append((key,thigh,calf,goal,upper,lower,hip,q[i]))
        drops.append(drop)
        frames.append(goals)
    # Approach the reach limit over several samples. Never raise the pelvis
    # above the per-frame bound, which would otherwise stretch a planted leg.
    height=np.array([p['pelvis'].translation.z for p in poses])
    limit=height+np.array(drops)
    envelope=np.min(np.vstack([np.pad(limit,3,mode='edge')[j:j+n]+.003*(j-3)**2 for j in range(7)]),axis=0)
    filtered=np.convolve(np.pad(envelope,2,mode='edge'),np.array([1,2,3,2,1])/9.,'valid')
    drops=np.minimum(limit,filtered)-height
    for i,(pose,goals) in enumerate(zip(poses,frames)):
        drop=float(drops[i])
        pose['pelvis'].translation.z+=drop
        for key,thigh,calf,goal,upper,lower,hip,foot_q in goals:
            pole=pose[calf].translation-hip
            hip.z+=drop
            q1,q2,err=geom.solve_two_bone(hip,goal,pole,upper,lower,pose[thigh].to_quaternion(),pose[calf].to_quaternion())
            residual.append(err)
            for bone,q in ((thigh,q1),(calf,q2),(key,foot_q)):
                p=pose[bone].translation.copy()
                pose[bone]=q.to_matrix().to_4x4()
                pose[bone].translation=p
    return dict(segments=segments,maximumHipDropCm=float(-100*min(drops)),maxReachErrorMm=max(residual)*1000)
