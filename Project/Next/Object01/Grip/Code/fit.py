"""Solve a controlled cylindrical grasp using the weighted Contour8 surface."""
import argparse
from scipy.optimize import least_squares
from model import N, SEG, WT, ahp, gap, matrices, np, Path, rig


def close(scale):
    # cm and degrees. Negative X at the cuff, +Y to the right of the cup.
    reduction = (1. - scale) * 4.
    seed = np.array([-7.7, 7.55 - reduction, 5.85, 4, 0, -5,
                     1., .4, 2.8, 4.,    # lateral MCP rotations
                     7, 26, 14, 14, 25, 14, 12, 19, 14, -3, 6, 5,
                     -31, -9, 53, -4, 2])
    sigma = np.array([.65, .65, .35, 6., 4., 5., 2., 1.5, 1.6, 2.,
                      8, 10, 10, 8, 10, 10, 8, 10, 10, 8, 10, 10, 10, 12, 9, 9, 11])
    # Avoid pulling every segment to the wall. The little finger and proximal
    # segments remain free to curl. Main opposing pads receive a soft attraction.
    def residual(v):
        x = seed + v * sigma
        vertices = WT @ matrices(x)[0]
        d = gap(vertices, scale)
        mins = np.full(17, np.inf)
        np.minimum.at(mins, SEG[:N], d[:N])
        return np.r_[v,
                     (mins[[0, 4, 7, 10, 16]] - .027) * [3, 8, 11, 5, 13],
                     (mins[[3, 6, 9, 13, 15]] - .07) * [1.4, 2., 1., 1.5, 1.],
                     np.minimum(mins - .018, 0.) * 80,
                     min(d[N:].min() - .04, 0.) * 80,
                     min(vertices[:, 2].min() - .33, 0.) * 35,
                     max(vertices[:, 2].max() - 10.4, 0.) * 8]
    fit = least_squares(residual, np.zeros(27), bounds=(-2.8, 2.8), ftol=1.e-5, max_nfev=100)
    return seed + fit.x * sigma


def animate(closed, steps=31):
    x = closed.copy()
    x[:3] += [-3.6, 2.55, .65]
    x[6:10] = [4., .6, 0., -.25]
    x[10:22] = [-16, -9, 2, -14, -6, 3, -13, -5, 4, -10, -5, 6]
    x[22:27] = [-25., -4., 47., -6., -1.]
    t = np.linspace(0., 1., steps)[:, None]
    path = x + (closed - x) * t
    # The hand approaches the wall before the finger joints finish closing.
    path[:, :3] = closed[:3] + (x[:3] - closed[:3]) * (1. - t) ** 1.6
    return path


def export(x, path, left=False, fps=30., available=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    m = rig(x, left, fps)
    if available is not None:
        m["valid"][:, int(left)] = available
        m["risk"][~np.asarray(available), int(left)] = 1.
    ahp.pack(m, path)
    np.savez_compressed(path.with_suffix(".npz"), params=x, **m)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for name, scale in [("Normal", 1.), ("Small", .8)]:
        x = animate(close(scale))
        print(name, np.round(x[-1], 3))
        export(x, args.output / (name + ".ahp"))
        export(x, args.output / ("L" + name + ".ahp"), True)
