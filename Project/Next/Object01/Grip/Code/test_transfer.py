"""CPU fixtures, including independent non-lifting cases. No UE or capture inputs."""
import json
from transfer import Path, np, ahp, run, driver, VIEW
from model import UE, rig
from inspect_grip import unpack


def fixture(path, library):
    z = np.linspace(0., 1., 31)
    with np.load(library / "Normal.npz") as data:
        base = data["params"]
    x = np.concatenate([base[:1].repeat(12, axis=0), base, base[-1:].repeat(42, axis=0),
                        base[::-1], base[:1].repeat(12, axis=0)])
    g = np.r_[np.zeros(12), z, np.ones(42), z[::-1], np.zeros(12)]
    phases = np.repeat([0, 1, 2, 3, 4], [12, 31, 42, 31, 12])
    arc = np.zeros(len(x))
    arc[phases == 2] = np.sin(np.linspace(0, np.pi, 42))**2
    x[:, 2] += 10.*arc
    x[:, 0] -= 8.*arc
    x[:, 1] += 2.*arc
    # Deliberately alter the approach pose relative to the library.
    x[:, 10] += 7*(1.-g)
    motion = rig(x)
    to_camera = UE.T @ VIEW.T @ UE
    motion["P"] = motion["P"] @ to_camera.T + [2., 7., 43.]
    motion["Q"] = to_camera @ motion["Q"]
    motion["valid"][2:5, 0] = False
    ahp.pack(motion, path/"fake.ahp")
    rows = [dict(frame=i, valid=bool(motion["valid"][i,0]),
                 observed=bool(motion["valid"][i,0] and i != 9),
                 phase=int(p), grip=float(g[i])) for i,p in enumerate(phases)]
    for case, phase in [("controlled", None), ("near", 0), ("touch", 1), ("unknown", -1)]:
        values = rows if phase is None else [
            dict(r, phase=phase, grip=r["grip"] if phase == 1 else 0.) for r in rows]
        (path/(case+".json")).write_text(json.dumps(dict(frames=values, kind="fixture")), encoding="utf8")
    return path/"fake.ahp"


def check(path, library):
    path.mkdir(exist_ok=False, parents=True)
    source = fixture(path, library)
    for case in ("near", "touch", "unknown"):
        d = driver(source, path/(case+".json"))
        assert np.all(d["cup"] == 0.) and np.all(d["quat"][:, 3] == 1.)
    missing = json.loads((path/"controlled.json").read_text())
    # Loss of a grip in mid-air must not move the object back to its base.
    for row in missing["frames"][60:67]:
        row.update(valid=False, observed=False)
    (path/"gap.json").write_text(json.dumps(missing), encoding="utf8")
    gap = driver(source, path/"gap.json")
    assert np.all(gap["phase"][60:67] == -1)
    assert gap["cup"][59,2] > 1.
    assert np.allclose(gap["cup"][59:68], gap["cup"][59])
    assert np.allclose(gap["quat"][59:68], gap["quat"][59])
    scrambled = json.loads((path/"controlled.json").read_text())
    scrambled["frames"].reverse()
    (path/"wrong_time.json").write_text(json.dumps(scrambled), encoding="utf8")
    try:
        driver(source, path/"wrong_time.json")
    except ValueError:
        pass
    else:
        raise AssertionError("Rejected timestamp test failed")
    out = path/"Checked"
    run(source, path/"controlled.json", library, out)
    frozen = json.loads((out/"manifest.json").read_text())
    assert frozen["missing"] == 3 and frozen["inferred"] == 1
    assert frozen["maxCm"][2] > 6
    assert (out/"Unadjusted.ahp").read_bytes() == source.read_bytes()
    for stem in ("S2A_Normal", "S2A_Small"):
        result = json.loads((out/"Checks"/(stem+".json")).read_text())
        assert result["maxRestTranslationErrorMm"] < .001
        assert result["missingFrames"] == 3 and result["validFrames"] == 125
        assert result["all"]["selfIntersectFrames"] == 0
        assert result["all"]["wall_bound_mm"]["min"] > 0
        assert result["all"]["handle_bound_mm"]["min"] > 0
        assert result["hold"]["frames"] == 42
        for name in ("index", "middle", "thumb"):
            assert result["hold"][name]["maxMm"] < 1
        p, _, *_ = unpack(out/(stem+".ahp"))
        assert np.all(np.linalg.norm(p[2:5, 0], axis=1)>250.)
        mask = np.array([row["phase"] == 2 for row in scrambled["frames"]])[::-1]
        assert np.ptp(p[mask, :33], axis=0).max() < 1.e-4
    print("PASS: non-lifting cases, timestamp rejection, gaps, hold, two sizes and surface bounds")


if __name__ == "__main__":
    import sys
    check(Path(sys.argv[1]), Path(sys.argv[2]))
