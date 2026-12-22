"""Reproduce the unmodified UI04 single ZIP estimator with both sides enabled."""

from run_pair import D, data_a, calibrate, stats, np, extract_aux
from UI04.solver import fit

data = data_a()
obs = extract_aux(data, D / "A")
af = fit([obs])
stats(obs, af)
np.savez_compressed(D / "old_obs.npz", **obs)
options = dict(hand="both", stabilize=False)
try:
    r = calibrate(data, obs, af, options)
    print("UI04 BOTH", r["valid"].sum(0), r["stops"])
    np.savez_compressed(D / "old.npz", **{k: v for k, v in r.items() if k != "stops"})
except ValueError as exc:
    print("UI04 no valid hands", exc)
