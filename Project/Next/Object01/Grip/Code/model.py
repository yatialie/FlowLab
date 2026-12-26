"""Contour8 FK and skinning in UE cm, in the frame centred below the cup."""
import os
import sys
from pathlib import Path

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "Hands/AutoHands8/Tools"))
import numpy as np
from scipy.sparse import csr_matrix
from scipy.spatial.transform import Rotation as R
import stream as ahp
from surface import A, skin, nail, input0, children, pairs, Wold

UE = ahp.Y @ ahp.C
RIGHT = np.array([[0., 1., 0.], [1., 0., 0.], [0., 0., 1.]])
PLANE = np.diag([1., -1., 1.])
MIRROR = np.diag([-1., 1., 1.])
NAMES = ("index", "middle", "ring", "little", "thumb")
V = np.vstack((skin["V"], nail["V"]))
W = np.vstack((skin["W"], nail["W"]))
N = len(skin["V"])
SEG = np.r_[Wold.argmax(1), nail["W"].argmax(1)]
LABELS = np.where(SEG > 1, (SEG - 2) // 3, 5)
WT = csr_matrix((W[..., None] * np.c_[V, np.ones(len(V))][:, None]).reshape(len(V), -1))


def fk(settings):
    """Return original bone pivots and orthogonal bases. UE includes handedness change."""
    x = np.atleast_2d(settings)
    n = len(x)
    wrist = x[:, :3]
    palm = R.from_euler("xyz", x[:, 3:6], degrees=True).as_matrix() @ RIGHT
    arm = R.from_euler("zy", np.tile([-26., 6.], (n, 1)), degrees=True).as_matrix() @ RIGHT
    angles = np.zeros((n, 5, 3, 3))
    angles[:, :4, 0, 0] = x[:, 6:10]
    angles[:, :4, :, 2] = x[:, 10:22].reshape(n, 4, 3)
    angles[:, 4, 0] = x[:, 22:25]
    angles[:, 4, 1, 2] = x[:, 25]
    angles[:, 4, 2, 2] = x[:, 26]
    local = R.from_euler("xyz", angles.reshape(-1, 3), degrees=True).as_matrix().reshape(n, 5, 3, 3, 3)
    q0 = palm[:, None] @ local[:, :, 0]
    q1 = q0 @ local[:, :, 1]
    q2 = q1 @ local[:, :, 2]
    base = wrist[:, None] + input0["J"][:, 0] @ palm.swapaxes(-1, -2)
    next1 = base + (q0 @ input0["E"][:, 0, :, None])[..., 0]
    next2 = next1 + (q1 @ input0["E"][:, 1, :, None])[..., 0]
    q = np.concatenate([palm[:, None], arm[:, None],
                        np.stack([q0, q1, q2], axis=2).reshape(n, 15, 3, 3)], axis=1)
    p = np.concatenate([wrist[:, None], wrist[:, None],
                        np.stack([base, next1, next2], axis=2).reshape(n, 15, 3)], axis=1)
    return p, q


def matrices(x):
    p, q = fk(x)
    rel = q[:, pairs].swapaxes(-1, -2) @ q[:, children]
    arc = R.from_rotvec(R.from_matrix(rel.reshape(-1, 3, 3)).as_rotvec() * .5)
    all_q = np.concatenate([q, q[:, pairs] @ arc.as_matrix().reshape(rel.shape)], axis=1)
    all_p = np.concatenate([p, p[:, children]], axis=1)
    transl = all_p - (all_q @ A[..., None])[..., 0]
    return np.concatenate([all_q, transl[..., None]], axis=-1).transpose(0, 1, 3, 2).reshape(len(p), -1, 3)


def rig(x, left=False, fps=30.):
    p, q = fk(x)
    n = len(p)
    both_p = np.stack([p, p @ PLANE], axis=1) @ UE
    both_q = UE.T @ np.stack([q, PLANE @ q @ MIRROR], axis=1)
    valid = np.zeros((n, 2), dtype=bool)
    valid[:, int(left)] = True
    return dict(P=both_p, Q=both_q, valid=valid, fps=fps, cuts=np.zeros(n, bool),
                focal=960., size=(1920, 1080), risk=np.zeros((n, 2)))


def gap(points, scale=1.):
    """Distance to the side of the tapered cup. Negative means inside its envelope."""
    z = points[..., 2]
    slope = (.54 * scale) / 10.6
    wall = (np.hypot(points[..., 0], points[..., 1]) - z * slope - 3.8 * scale) / np.hypot(1., slope)
    return np.maximum(wall, np.maximum(-z, z - 10.6))
