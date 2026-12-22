"""Transfer wrist poses and finger directions to the same fixed Contour8 rig as the desktop player."""

import numpy as np
from scipy.spatial.transform import Rotation
from fusion import norm, unit
from joints import basis
from surface import input0
from UI04.sensor import check


def swing(a, b):
    """Shortest-arc rotation, including antipodal rays."""
    a, b = unit(a), unit(b)
    axis = np.cross(a, b)
    n = norm(axis)
    angle = np.arctan2(n, (a * b).sum(-1))
    rev = (n < 1e-7) & (angle > 2.0)
    if rev.any():
        axis[rev] = np.cross(a[rev], np.eye(3)[np.argmin(abs(a[rev]), axis=-1)])
    vec = angle[..., None] * unit(axis)
    return Rotation.from_rotvec(vec.reshape(-1, 3)).as_matrix().reshape(*n.shape, 3, 3)


def retarget(points, valid, observed, size, focal, fps, risks):
    # Input is L/R, wrist followed by thumb, index, middle, ring, little.
    # The player uses R/L and puts the thumb last. Handedness changes only once.
    n = len(points)
    valid = valid[:, ::-1]
    frame = basis(points)[:, ::-1].copy()
    wrist = points[:, ::-1, 0].copy()
    wrist[~valid] = [0, 0, 40]
    mirror = np.array([np.eye(3), np.diag([-1.0, 1.0, 1.0])])
    frame[~valid] = np.broadcast_to(mirror, frame.shape)[~valid]
    check(
        np.isfinite(frame).all() and np.allclose(np.abs(np.linalg.det(frame)), 1, atol=0.001),
        "无法确定可靠的掌面方向。",
    )
    # Apply the new directions to the rig's original offsets. This preserves all bone lengths.
    fingers = points[:, ::-1, 1:].reshape(n, 2, 5, 4, 3)[:, :, [1, 2, 3, 4, 0]]
    targets = np.diff(fingers, axis=3)
    rest = np.asarray(input0["E"], float)
    rotations = np.empty((n, 2, 5, 3, 3, 3))
    base = np.broadcast_to(frame[:, :, None], (n, 2, 5, 3, 3))
    for i in range(3):
        ray = np.einsum("nhfij,fj->nhfi", base, rest[:, i])
        dest = np.where(valid[..., None, None], targets[:, :, :, i], ray)
        base = swing(ray, dest) @ base
        rotations[:, :, :, i] = base
    segments = np.einsum("nhfdij,fdj->nhfdi", rotations, rest)
    roots = wrist[:, :, None] + input0["J"][:, 0] @ frame.swapaxes(-1, -2)
    joints = np.concatenate([roots[:, :, :, None], roots[:, :, :, None] + segments.cumsum(3)], axis=3)
    # Forearm roll is a display estimate, not a measured elbow or shoulder.
    direction = unit(np.array([[-0.50, -0.8, 0.5], [0.50, -0.8, 0.5]]) + 0.65 * frame[..., 1])
    forearm = swing(frame[..., 1], direction) @ frame
    raw = np.concatenate(
        [frame[:, :, None], forearm[:, :, None], rotations.reshape(n, 2, 15, 3, 3)], axis=2
    )
    rotation = raw @ mirror[:, None]
    pos = np.concatenate(
        [wrist[:, :, None], wrist[:, :, None], joints[:, :, :, :3].reshape(n, 2, 15, 3)], axis=2
    )
    kps = np.concatenate([wrist[:, :, None], joints.reshape(n, 2, 20, 3)], axis=2)
    check(
        np.isfinite(pos).all() and np.allclose(np.linalg.det(rotation), 1, atol=0.001), "手模旋转无效。"
    )
    return dict(
        P=pos,
        Q=rotation,
        kps=kps,
        valid=valid,
        obs=observed[:, ::-1],
        size=size,
        focal=focal,
        fps=fps,
        risk=risks[:, ::-1],
        cuts=np.zeros(n, bool),
    )
