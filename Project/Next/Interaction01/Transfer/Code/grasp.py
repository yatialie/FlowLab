"""Shape-only hand fitting and rigid-motion utilities. Local units are cm."""
import kinematics as k
from kinematics import np, Rot
from scipy.optimize import least_squares


def quat(m):
    return Rot.from_matrix(m).as_quat()


def mix(a, b, t):
    rv = Rot.from_matrix(b @ a.swapaxes(-1, -2)).as_rotvec()
    return Rot.from_rotvec(rv*t[..., None]).as_matrix() @ a


def smooth(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


class Solid:
    def __init__(self, spec):
        self.shape = spec["shape"]
        if self.shape not in ("box","cylinder"):
            raise ValueError("unsupported geometry")
        self.h = np.array(spec["size_cm"], dtype=float)/2.
        if self.h.shape != (3,) or np.any(self.h <= 0.) or not np.isfinite(self.h).all():
            raise ValueError("invalid size")
        if self.shape == "cylinder" and not np.isclose(self.h[0], self.h[1]):
            raise ValueError("a circular section requires equal diameters")

    def sdf(self, x):
        if self.shape == "box":
            d = np.abs(x)-self.h
            a,b,c = np.moveaxis(d, -1, 0)
            return (np.sqrt(np.maximum(a, 0.)**2+np.maximum(b, 0.)**2+np.maximum(c, 0.)**2)
                    + np.minimum(np.maximum(a, np.maximum(b, c)), 0.))
        a = np.hypot(x[..., 0], x[..., 1])-self.h[0]
        b = np.abs(x[..., 2])-self.h[2]
        return np.hypot(np.maximum(a, 0.), np.maximum(b, 0.))+np.minimum(np.maximum(a, b), 0.)

    def extent(self, normal):
        n = np.abs(normal)
        if self.shape == "box":
            return np.sum(n*self.h, -1)
        return self.h[0]*np.hypot(n[..., 0], n[..., 1])+self.h[2]*n[..., 2]

    def side(self, contact, default):
        """Nearest side normal, parallel to the spanning plane of the solid."""
        d = np.asarray(contact, float).copy()
        d[2] = 0.
        if np.linalg.norm(d) < .25:
            d = np.asarray(default, float)
        if self.shape == "cylinder":
            return k.unit(d)
        i = int(np.argmax(abs(d[:2])/self.h[:2]))
        return np.eye(3)[i] * (1. if d[i] >= 0 else -1.)

    def shift(self, points, direction, margin=.03):
        """Find a separating translation along an outward ray."""
        if self.sdf(points).min() >= margin:
            return 0.
        lo, hi = 0., self.extent(direction)-np.min(points @ direction)+margin
        for _ in range(15):
            test = (lo+hi)*.5
            if self.sdf(points+direction*test).min() >= margin:
                hi = test
            else:
                lo = test
        return hi


SAMPLES = np.arange(0, len(k.V), 12)
SPARSE = k.WT[SAMPLES]
SAMP_SEG = np.where(SAMPLES < k.N, k.SEG[SAMPLES], 17)
FULL_SEG = np.where(np.arange(len(k.V)) < k.N, k.SEG, 17)
PAD = np.array([k.V[:k.N][k.SEG[:k.N] == j].mean(0) - k.A[j] for j in k.TIPS])
VIRTUAL = np.array([k.V[:k.N][k.SEG[:k.N] == j].mean(0) for j in k.TIPS])
NAIL = np.array([k.V[k.N:][k.SEG[k.N:] == j].mean(0) for j in k.TIPS])
RAY = k.unit(k.E[:,2])
DORSAL = k.unit((NAIL-VIRTUAL)-RAY*((NAIL-VIRTUAL)*RAY).sum(1,keepdims=True))


def grip(solid, side, wrist, hand_basis, angles, normal=None, search=0):
    """One optimization per contiguous grip. No lookup of object or hand poses."""
    s = 1. if side == "R" else -1.
    normal = solid.side(wrist + 6.*hand_basis[:, 1], [0., s, 0.]) if normal is None else normal
    top = np.array([0., 0., 1.])
    along = s*np.cross(normal, top)
    half = solid.extent(normal)
    width = solid.extent(along)
    height = solid.h[2]
    # Place the palm along the approach side. A thin edge needs space for the
    # thumb above the edge and the remaining pads along its front.
    ref = k.axes(normal, along, side)
    basis = mix(ref, hand_basis, np.array(.16))
    centre = np.clip(wrist @ along+7., -.52*width, .52*width)
    if solid.shape == "cylinder":
        centre = 0.
    origin = (half+2.8)*normal + (centre-7.)*along
    origin[2] = np.clip(wrist[2], -.3*height, .3*height)
    # The joint prior is derived from the measured hand and its neutral bind.
    # Target pad positions are generated from the solid's local dimensions.
    prior = angles*.45
    aims = np.zeros((5,3))
    spread = VIRTUAL[:, 2]
    close_weights=np.array([7.,7.,4.,2.,9.])
    if solid.shape == "cylinder":
        phi = np.linspace(1.55, .73, 4)
        phi = np.r_[phi, -1.]
        aims = (np.cos(phi)[:, None]*normal + np.sin(phi)[:, None]*along)*(half+.5)
        aims[:, 2] = np.clip(spread, -height+.25, height-.25)
    else:
        proj = np.clip(centre+VIRTUAL[:, 1]-7., -.94*width, .94*width)
        aims = (half+.63)*normal + proj[:, None]*along
        aims[:, 2] = np.clip(spread, -.89*height, .89*height)
        aims[4] = (half-min(1.7, half*.38))*normal + np.clip(centre-1., -width, width)*along
        aims[4, 2] = height+.6
        if height > np.ptp(spread)*.65:
            aims[4] = (half+.65)*normal + np.clip(centre-3., -width, width)*along + top*3.
        # When the section is thinner than the thumb-index opposition, use
        # its two broad faces. No object-specific dimension or saved pose.
        pinch = smooth((np.ptp(spread)-height*2.)/5.)
        inset = min(half*.48, 2.3)
        origin += pinch*(normal*.75 - top*(spread[0]+height))
        pad = (half-inset)*normal + proj[:,None]*along
        pad[:,2] = -(height+.60)
        pad[4,2] = height+.62
        aims = (1.-pinch)*aims + pinch*pad
    if search:
        # Estimate an additional initialization directly from the anatomical
        # fingertip span and the projected solid cross section. No saved joint
        # angles are used. Vary the approach, not the shape of the fingers.
        radius = max(.2, min(width,half))
        reach = np.linalg.norm(VIRTUAL[0]-VIRTUAL[-1])
        narrow = np.clip(1.-2.*radius/reach,0.,1.)
        origin -= along*(.50+.50*narrow)*.5*(VIRTUAL[0,1]-VIRTUAL[-1,1])
        if solid.shape=="box" and height<radius:
            basis = k.axes(normal-top*min(1.,radius/reach),along,side)
        if search==2:
            basis = k.axes(normal+.52*top,along,side)
        if solid.shape=="cylinder":
            aims[4,2]=np.clip(aims[:2,2].mean(),-.7*height,.7*height)
        close_weights=np.array([13.,9.,3.,1.,22.])
    if search>=3:
        raw=aims.copy()
        if solid.shape=="cylinder":
            raw[:,2]=0.
            facing=k.unit(raw)
        else:
            index=np.argmax(abs(aims)-solid.h,axis=1)
            facing=np.eye(3)[index]*np.sign(aims[np.arange(5),index])[:,None]
    scale = np.r_[[3.]*3, np.deg2rad([20.,20.,23.]), np.deg2rad([4.5]*4+[20.,26.,17.]*4+[31.,26.,38.,24.,24.])]
    start = np.r_[origin, [0.]*3, prior]
    lo = np.r_[origin-6.,[-1.25]*3, k.LO]
    hi = np.r_[origin+6.,[1.25]*3, k.HI]
    def decode(y):
        x = start + y*scale
        return x[:3], Rot.from_rotvec(x[3:6]).as_matrix() @ basis, x[6:]
    def residual(y):
        p, q, a = decode(y)
        pivot, ori = k.fk(p[None], q[None], a[None])
        balls = pivot[0,k.BALL]+(ori[0,k.BALL] @ k.CENTRE[...,None])[...,0]
        delta = balls[k.SELF_A]-balls[k.SELF_B]
        conflict = np.minimum(0., np.linalg.norm(delta, axis=-1)
                              -.97*(k.RADIUS[k.SELF_A]+k.RADIUS[k.SELF_B]))
        pads = pivot[0,k.TIPS] + (ori[0,k.TIPS] @ PAD[...,None])[...,0]
        v = k.surface(pivot, ori, weight)[0]
        d = solid.sdf(v)
        mins = np.full(18, 1.e3)
        np.minimum.at(mins, seg, d)
        bends = a[4:16].reshape(4,3)
        nail_prior=[]
        if search>=3:
            dorsal=(ori[0,k.TIPS] @ DORSAL[...,None])[...,0]
            nail_prior=((dorsal-facing)*np.array([1.,1.,.5,.3,4.])[:,None]).ravel()
        return np.concatenate((y, (pads-aims).ravel()*.97,
                               (bends[:,2]-.58*bends[:,1])*2., conflict*12.,
                               np.minimum(0., mins-(.053 if search else .035))*strength,
                               (mins[k.TIPS]-.06)*close_weights,
                               [min(0., mins[-1]-(.16 if search>=3 else .06))*strength],
                               nail_prior))
    y = np.zeros(len(start))
    for weight, seg, strength, steps in [(SPARSE, SAMP_SEG, 12., 27), (k.WT, FULL_SEG, 38., 10)]:
        fit = least_squares(residual, y, bounds=((lo-start)/scale,(hi-start)/scale),
                            ftol=3.e-4, max_nfev=steps)
        y = fit.x
    p, q, a = decode(y)
    pivot, ori = k.fk(p[None],q[None],a[None])
    p += normal*solid.shift(k.surface(pivot,ori)[0], normal, .015)
    return p, q, a, normal
