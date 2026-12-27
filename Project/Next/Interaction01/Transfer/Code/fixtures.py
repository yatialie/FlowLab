"""Deterministic synthetic contract tests. No production media or measured poses."""
import sys
from pathlib import Path
from fit import k, np, Rot, Solid, grip, smooth, output, save


def fixture(out, shape="box", size=(20., 16., 5.), sides="LR", fps=30):
    out.mkdir(parents=True, exist_ok=False)
    target = dict(shape=shape, size_cm=list(size), color=[52,139,169])
    solid = Solid(target)
    t = np.arange(4*fps)/fps
    n = len(t)
    g = smooth((t-.22)/.68) * smooth((3.67-t)/.65)
    active = (t >= .90)&(t < 3.)
    arc = np.sin(np.clip((t-1.)/1.85, 0., 1.)*np.pi)**2
    centre = np.column_stack((-6.*arc, 3.*arc, solid.h[2]+2.+11.*arc))
    orient = Rot.from_rotvec(arc[:,None]*[.41,.14,-.19]).as_matrix()
    pose = np.column_stack((centre, Rot.from_matrix(orient).as_quat()))
    locks, hands = {}, {}
    for side in k.SIDES:
        s = 1. if side=="R" else -1.
        normal = np.array([0.,s,0.])
        basis = k.axes(normal, np.array([1.,0.,0.]), side)
        wrist = np.array([-7., s*(solid.h[1]+3.), 0.])
        p,q,a,d = grip(solid,side,wrist,basis,np.zeros(21))
        pos = centre+(orient @ (p+(1.-g[:,None])*[-8.,s*9.,2.])[...,None])[...,0]
        rot = orient @ q
        arm = k.arm_frame(rot,side,np.tile([1.,-.32*s,-.12],(n,1)))
        hands[side] = (*k.fk(pos,rot,g[:,None]*a,arm),np.full(n,side in sides))
        locks[side] = active & (side in sides)
    save(out/"clip.json",output(out,target,fps,pose,np.ones(n,bool),hands,locks,"ok",[],np.zeros(n)))
    save(out/"fixture.json",dict(method="synthetic geometric solver smoke test", sourceVideo=None))


if __name__ == "__main__":
    fixture(Path(sys.argv[1]))
