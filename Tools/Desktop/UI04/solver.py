"""Head03 pose fitting core, kept independent of surface depth. Only one RGB camera is used."""

from pathlib import Path
import sys
import numpy as np
from fusion import unit, runs
from joints import basis
from UI04.observations import fill, static_hand

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "FlowHMR/runtime/environments/cu121/site-packages"))
import torch

torch.set_num_threads(1)
device = "cpu"
torch.backends.cuda.matmul.allow_tf32 = False


def ft(x):
    return torch.as_tensor(np.ascontiguousarray(x), dtype=torch.float32, device=device)


def arr(x):
    return x.detach().cpu().numpy()


def normt(x):
    return torch.linalg.vector_norm(x, dim=-1)


eye = ft(np.eye(3))


def rot(v):
    x, y, z = (v * 0.5).unbind(-1)
    m = torch.stack([x * 0, -z, y, z, x * 0, -x, -y, x, x * 0], -1).reshape(*v.shape[:-1], 3, 3)
    return eye + 2 * (m + m @ m) / (1 + 0.25 * v.square().sum(-1, keepdim=True))[..., None]


def robust(v, s):
    return (torch.sqrt(1 + v.square().sum(-1) / (s * s)) - 1) * (2 * s * s)


def view_init(recs):
    xs = np.stack([r["x"] for r in recs])
    q = np.stack([r["q"] for r in recs])
    ok = q.sum(0) > 0
    # Metric depth is only a soft prior. Solve a weighted least-squares ray intersection in cm.
    direct = np.stack([r["obs"] for r in recs])
    valid = ok.copy()
    for h in range(2):
        for i, j in runs(~ok[:, h]):
            if i > 0 and j < len(ok) and j - i <= 12:
                valid[i:j, h] = True
    weights = q / q.sum(0).clip(1.0e-6)
    x = fill((xs * weights[..., None, None]).sum(0), ok)
    wrist = x[:, :, 0]
    H = 0.10 * np.broadcast_to(np.eye(3), (*wrist.shape, 3)).copy()
    rhs = 0.10 * wrist.copy()
    for r, w in zip(recs, weights):
        ray = r["rays"][:, :, 0]
        P = (np.eye(3) - ray[..., None] * ray[..., None, :]) * w[..., None, None]
        H += P
        rhs += np.einsum("nhij,nj->nhi", P, r["center"])
    w0 = np.linalg.solve(H, rhs[..., None])[..., 0]
    for h in range(2):
        for i, j in runs(~ok[:, h]):
            if i > 0 and j < len(ok):
                alpha = np.linspace(0, 1, j - i + 2)[1:-1]
                w0[i:j, h] = w0[i - 1, h] + alpha[:, None] * (w0[j, h] - w0[i - 1, h])
    # Align orthogonal bases on the sphere. Build estimates in the local hand frame.
    B = np.stack([basis(xx) for xx in xs])
    avg = fill((B * weights[..., None, None]).sum(0), ok)
    for side in range(2):
        if not ok[:, side].any():
            avg[:, side] = B[0, :, side]
    u, s, v = np.linalg.svd(avg)
    base = u @ v
    assert np.all(np.linalg.det(base)[:, 0] < 0) and np.all(np.linalg.det(base)[:, 1] > 0)
    local = (xs - xs[:, :, :, :1]) @ B
    dirs = unit(np.diff(local[:, :, :, 1:].reshape(len(recs), len(ok), 2, 5, 4, 3), axis=4))
    d = unit(fill((dirs * weights[..., None, None, None]).sum(0), ok))
    pitch = np.unwrap(np.arctan2(-d[..., 0], d[..., 1]), axis=3)
    pitch[:, :, 1:, 0] = pitch[:, :, 1:, 0].clip(-0.4, 1.85)
    pitch[:, :, 1:, 1] = pitch[:, :, 1:, 1].clip(-0.45, 3.35)
    pitch[:, :, 1:, 2] = pitch[:, :, 1:, 2].clip(-0.5, 4.7)
    splay = np.arcsin(d[..., 2].clip(-0.999, 0.999))
    return valid, direct, w0, base, pitch, splay


def fit(recs, steps=240):
    valid, direct, initial, B, pitch, splay = view_init(recs)
    n = len(valid)
    base = ft(B)
    t0 = ft(initial)
    l0 = ft(pitch)
    p0 = ft(splay)
    roots, lengths = map(ft, static_hand())
    # Fixed segment lengths across all frames and views, including the static distal markers.
    a = torch.zeros((n, 2, 36), device=device, requires_grad=True)

    def decode():
        wrist = t0 + a[..., :3] * 2.6
        basis_t = rot(a[..., 3:6] * 0.23) @ base
        phi = l0 + a[..., 6:21].reshape(n, 2, 5, 3) * 0.47
        elev = p0 + a[..., 21:].reshape(n, 2, 5, 3) * 0.28
        ray = torch.stack([-phi.sin() * elev.cos(), phi.cos() * elev.cos(), elev.sin()], -1)
        local = torch.cat(
            [
                roots[None, :, :, None].expand(n, -1, -1, -1, -1),
                roots[None, :, :, None] + (ray * lengths[..., None]).cumsum(-2),
            ],
            3,
        )
        rel = local.reshape(n, 2, 20, 3) @ basis_t.transpose(-2, -1)
        key = wrist[:, :, None] + torch.cat([torch.zeros_like(wrist[:, :, None]), rel], 2)
        return key, basis_t, phi, elev, ray

    streams = []
    for r in recs:
        x = ft(r["x"])
        t = x[:, :, :1]
        z = x - t
        dr = unit(np.diff(r["x"][:, :, 1:].reshape(n, 2, 5, 4, 3), axis=3))
        rays = ft(r["rays"])
        center = ft(r["center"])[:, None, None, :]
        streams.append(
            (x, z, ft(dr), rays, center, ft(r["weights"]) / len(recs), ft(r["q"]) / len(recs))
        )
    w2 = ft([1.45] + [0.65, 0.64, 0.9, 1.62] * 5)
    w3 = ft([0.0] + [0.9, 0.51, 0.60, 1.03] * 5)
    v = ft(valid)
    pair = v[:-1] * v[1:]
    both = pair[:-1] * pair[1:]

    def cost():
        key, F, theta, elev, local = decode()
        rel = key - key[:, :, :1]
        dirs = (local.reshape(n, 2, 15, 3) @ F.transpose(-2, -1)).reshape(n, 2, 5, 3, 3)
        loss = 0.0
        for x, z, dr, rays, center, wt, q in streams:
            cam = key - center
            # Orthogonal point-to-ray error is in world units at both resolutions.
            residual = cam - (cam * rays).sum(-1, keepdim=True) * rays
            loss += (robust(residual, 1.12) * wt * w2).sum() * 1.6
            loss += (robust(rel - z, 1.72) * wt * w3).sum() * 0.28
            loss += (robust(key[:, :, 0] - x[:, :, 0], 4.2) * q).sum() * 0.085
            dd = robust(dirs - dr, 0.53)
            loss += (
                dd * (0.5 * wt[:, :, 1:].reshape(n, 2, 5, 4)[:, :, :, 1:] + 0.5 * q[..., None, None])
            ).sum() * 1.12
        # Flexion bounds and coupled distal joints. Thumb can oppose in both planes.
        change = torch.diff(theta[:, :, 1:], dim=-1)

        def bound(z, lo, hi):
            return ((z - hi).relu().square() + (lo - z).relu().square()).sum()

        loss += bound(theta[:, :, 1:, 0], -0.42, 1.84) * 14
        loss += bound(change[..., 0], -0.10, 1.98) * 26 + bound(change[..., 1], -0.18, 1.47) * 24
        loss += ((change[..., 1] - 0.61 * change[..., 0]).square()).sum() * 0.46
        loss += (
            bound(elev[:, :, 1:], -0.63, 0.63) * 11
            + torch.diff(elev[:, :, 1:], dim=-1).square().sum() * 1.35
        )
        loss += bound(torch.diff(theta[:, :, 0], dim=-1), -1.1, 1.47) * 5
        loss += bound(torch.diff(elev[:, :, 0], dim=-1), -1.26, 0.76) * 5
        loss += 0.012 * a[..., 3:].square().sum() + 0.005 * a[..., :3].square().sum()

        # Work in joint-local space for articulation continuity. No image-frame lag correction.
        def smooth(y, k1, k2, t):
            dy = y[1:] - y[:-1]
            ddy = dy[1:] - dy[:-1]
            return k1 * (robust(dy, t) * pair).sum() + k2 * (robust(ddy, t) * both).sum()

        loss += smooth(key[:, :, 0], 0.015, 1.6, 1.42)
        loss += smooth(F.flatten(2), 0.93, 10.0, 0.31)
        loss += smooth(local.flatten(2), 0.55, 3.0, 0.49)
        loss += smooth(rel[:, :, 4::4].flatten(2), 0.018, 0.32, 1.55)
        # Limited contact regularization, not a contact measurement or a prop.
        df = key[:, :, 1:].reshape(n, 2, 5, 4, 3)
        sep = normt(df[:, :, 1:, 1:] - df[:, :, :-1, 1:])
        loss += (1.43 - sep).relu().square().sum() * 1.75
        d12 = torch.cdist(key[:, 0, 1:], key[:, 1, 1:])
        loss += ((1.52 - d12).relu().square().sum((1, 2)) * v.prod(1)).sum() * 2.0
        return loss

    opt = torch.optim.Adam([a], lr=0.108, foreach=False)
    for i in range(steps):
        opt.param_groups[0]["lr"] = (
            0.10 if i < 55 else 0.050 if i < 115 else 0.022 if i < 170 else 0.009 if i < 215 else 0.003
        )
        opt.zero_grad(set_to_none=True)
        energy = cost()
        energy.backward()
        opt.step()
        if i in (0, steps - 1):
            print("ik", i, round(float(energy), 3), flush=True)
    with torch.no_grad():
        key, F, theta, elev, _ = decode()
        assert torch.isfinite(key).all()
        return dict(
            xyz=arr(key),
            valid=valid,
            direct=direct,
            palm=arr(F),
            flex=arr(theta),
            splay=arr(elev),
            energy=float(energy),
            steps=steps,
            init=initial,
        )
