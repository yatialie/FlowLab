"""Fixed Contour8 kinematics. Row points, column bases, UE world centimetres.

The canonical right-hand rest surface is shared. In UE, its basis has determinant
-1 on R and +1 on L. The reflected L bind and camera reflection are applied
only at the AHP1 boundary. Angles are radians relative to the neutral rig.
"""
import os
import sys
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "Hands/AutoHands8/Tools"))
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.sparse import csr_matrix
from scipy.ndimage import gaussian_filter1d
import stream
import skincheck
from surface import A, input0, pairs, children, xflips, Wold, skin, nail
import volumes

SIDES = "RL"
CAM = stream.Y @ stream.C
IDENT = np.eye(3)
J = input0["J"][:, 0]
E = input0["E"]
V = np.vstack((skin["V"], nail["V"]))
N = len(skin["V"])
SEG = np.r_[Wold.argmax(1), nail["W"].argmax(1)]
WEIGHT = np.vstack((skin["W"], nail["W"]))
WT = csr_matrix((WEIGHT[..., None] * np.c_[V, np.ones(len(V))][:, None]).reshape(len(V), -1))
TIPS = 4 + np.arange(5)*3
MCP = np.array([5, 9, 13, 17, 1])
HAND = np.array([0, 5, 9, 13, 17])
PALM = np.vstack((np.zeros(3), J[:4]))
BALL, CENTRE, RADIUS, DIGIT, ORDER, SELF_A, SELF_B = volumes.pairs()


def unit(v):
    return v/np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def proper(m, det=1.):
    u, _, v = np.linalg.svd(m)
    u[..., :, 2] *= (det*np.linalg.det(u @ v))[..., None]
    return u @ v


def axes(normal, forward, hand):
    """Physical palm basis from its dorsal and distal axes."""
    x = unit(normal)
    z = unit(np.cross(x, forward)) * (-1 if hand == "R" else 1)
    return np.stack([x, np.cross(z, x)*(-1 if hand == "R" else 1), z], -1)


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)


def smooth_runs(a, ok, sigma):
    result = a.copy()
    for b, e in runs(ok):
        if e-b > 2:
            result[b:e] = gaussian_filter1d(a[b:e], sigma, axis=0, mode="nearest")
    return result


def local_angles(points, wrist, basis):
    """Recover successive bend/spread angles from visible finger rays."""
    xyz = (points-wrist) @ basis
    delta = np.diff(xyz[MCP[:, None]+np.arange(4)], axis=1)
    out = np.zeros(21)
    q = np.tile(IDENT, (5, 1, 1))
    for k in range(3):
        good = np.isfinite(delta[:, k]).all(1) & (np.linalg.norm(delta[:, k], axis=1) > .15)
        new = unit(np.nan_to_num((delta[:, k, None] @ q)[:, 0]))
        ref = unit(E[:, k])
        turn = np.arctan2(new[:, 1], new[:, 0])-np.arctan2(ref[:, 1], ref[:, 0])
        turn = np.arctan2(np.sin(turn), np.cos(turn))
        angles = np.zeros((5, 3))
        angles[:, 2] = turn
        if k == 0:
            angles[:, 0] = np.arcsin(np.clip(new[:, 2], -1., 1.))-np.arcsin(ref[:, 2])
        angles[~good] = 0.
        if k == 0:
            out[:4] = angles[:4, 0]
            out[16:19] = angles[4]
        else:
            out[18+k] = angles[4, 2]
        out[4+k:16:3] = angles[:4, 2]
        q = q @ Rot.from_euler("xyz", angles).as_matrix()
    return out


def measured(points, side, fps):
    n = len(points)
    visible = np.isfinite(points[:, HAND]).all(-1)
    ok = visible[:, 0] & (visible.sum(1) >= 3)
    pos = np.zeros((n, 3))
    mat = np.tile(axes(np.array([0., 1. if side == "R" else -1., 0.]),
                       np.array([1., 0., 0.]), side), (n, 1, 1))
    angle = np.zeros((n, 21))
    sign = -1. if side == "R" else 1.
    for i in np.flatnonzero(ok):
        pts = points[i, HAND][visible[i]]
        src = PALM[visible[i]]
        dst = pts-pts[0]
        if np.linalg.svd(dst, compute_uv=False)[1] < .25:
            ok[i] = False
            continue
        pos[i] = pts[0]
        mat[i] = proper(dst.T @ src, sign)
        angle[i] = local_angles(points[i], pos[i], mat[i])
    return (smooth_runs(pos, ok, .033*fps), proper(smooth_runs(mat, ok, .043*fps), sign),
            np.clip(smooth_runs(np.clip(angle, LO, HI), ok, .035*fps), LO, HI), ok)


# Relative to the rig's already slightly curled joint axes. A lateral MCP
# angle and three hinge bends per digit, plus the three-axis thumb base.
LO = np.deg2rad([-15.]*4 + [-33., -16., -12.]*4 + [-69., -50., -32., -36., -26.])
HI = np.deg2rad([ 15.]*4 + [ 69.,  86.,  61.]*4 + [ 38.,  47.,  83.,  63.,  71.])


def fk(p, q, angles, fore=None):
    n = len(p)
    local = np.zeros((n, 5, 3, 3))
    local[:, :4, 0, 0] = angles[:, :4]
    local[:, :4, :, 2] = angles[:, 4:16].reshape(n, 4, 3)
    local[:, 4, 0] = angles[:, 16:19]
    local[:, 4, 1:, 2] = angles[:, 19:]
    local = Rot.from_euler("xyz", local.reshape(-1, 3)).as_matrix().reshape(n, 5, 3, 3, 3)
    q0 = q[:, None] @ local[:, :, 0]
    q1 = q0 @ local[:, :, 1]
    q2 = q1 @ local[:, :, 2]
    base = p[:, None] + J @ q.swapaxes(-1, -2)
    next1 = base + (q0 @ E[:, 0, :, None])[..., 0]
    next2 = next1 + (q1 @ E[:, 1, :, None])[..., 0]
    orient = np.concatenate((q[:, None], (q if fore is None else fore)[:, None],
                             np.stack([q0, q1, q2], 2).reshape(n, 15, 3, 3)), 1)
    pivots = np.concatenate((p[:, None], p[:, None],
                             np.stack([base, next1, next2], 2).reshape(n, 15, 3)), 1)
    return pivots, orient


def landmarks(p, q):
    """World-space 21 points in MediaPipe order, including actual distal ends."""
    tip = p[:, TIPS]+(q[:, TIPS] @ E[:, 2, :, None])[..., 0]
    joints = np.concatenate((p[:, 2:17].reshape(len(p), 5, 3, 3), tip[:, :, None]), 2)
    return np.concatenate((p[:, :1], joints[:, [4,0,1,2,3]].reshape(len(p), 20, 3)), 1)


def matrices(p, q):
    rel = q[:, pairs].swapaxes(-1, -2) @ q[:, children]
    arc = Rot.from_rotvec(Rot.from_matrix(rel.reshape(-1, 3, 3)).as_rotvec()*.5)
    full_q = np.concatenate((q, q[:, pairs] @ arc.as_matrix().reshape(rel.shape)), 1)
    full_p = np.concatenate((p, p[:, children]), 1)
    shift = full_p-(full_q @ A[..., None])[..., 0]
    return np.concatenate((full_q, shift[..., None]), -1).transpose(0, 1, 3, 2).reshape(len(p), -1, 3)


def surface(p, q, weights=WT):
    t = matrices(p, q)
    return (weights @ t.transpose(1, 0, 2).reshape(t.shape[1], -1)).reshape(
        weights.shape[0], len(t), 3).transpose(1, 0, 2)


def self_hits(p, q):
    t = matrices(p, q).reshape(len(p), 33, 4, 3).swapaxes(2, 3)
    both = np.ascontiguousarray(np.tile(t, (1, 2, 1, 1)), dtype="f")
    return skincheck.run(both, np.tile([True, False], (len(p), 1)), threads=2)[:, :, 0].sum(1)


def arm_frame(q, side, direction):
    """Bend the forearm toward the elbow without changing the wrist pivot."""
    old = q[:, :, 1]
    dst = unit(direction)
    axis = np.cross(old, dst)
    angle = np.arccos(np.clip((old*dst).sum(1), -1., 1.))
    turn = unit(axis)*np.minimum(angle*.82, np.deg2rad(63.))[:, None]
    return Rot.from_rotvec(turn).as_matrix() @ q


def export(path, hands, fps, review):
    n = len(review)
    pos = np.zeros((n, 2, 17, 3))
    ori = np.empty((n, 2, 17, 3, 3))
    valid = np.zeros((n, 2), bool)
    for k, side in enumerate(SIDES):
        p, q, ok = hands[side]
        pos[:, k] = p @ CAM
        ori[:, k] = CAM.T @ q @ np.diag(xflips[k])
        valid[:, k] = ok
    data = dict(P=pos, Q=ori, valid=valid, review=review,
                fps=fps, size=[1920, 1080], focal=960., cuts=np.zeros(n, bool), risk=np.zeros((n, 2)))
    stream.pack(data, path)
