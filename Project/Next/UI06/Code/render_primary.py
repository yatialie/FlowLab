"""UE player re-run for controlled foreground-only comparison using the same A measurements."""

from run_pair import D, data_a, load, calibrate, np, Path, sys
from UI04.export import export
from live8 import perform

d = data_a()
a = load(D / "A/obs.npz")
fit = load(D / "A/fit.npz")
settings = dict(hand="both", stabilize=False)
mono = calibrate(d, a, fit, settings)
root = D / "Primary"
out = root / "Export"
out.mkdir(parents=True, exist_ok=True)
source = Path(sys.argv[1]).resolve()
if "--render" in sys.argv:
    perform(source, root, out, root / "UE", out, "Performance")
else:
    fov = float(np.degrees(2 * np.arctan(d["width"] / 2 / np.median(d["K"][:, 0, 0]))))
    export(d, a, mono, settings, root, out, root, round(fov, 5))
    print("CONTROL", mono["valid"].sum(0))
