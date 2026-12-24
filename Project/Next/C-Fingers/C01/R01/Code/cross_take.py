"""Cross-take compatibility probe. This never updates the personal profile."""
from take import ROOT, RUN, load, norm, split, np, json, dump
from UI04.sensor import read_archive
from shape import import_profile, compatible, metric_samples
from metrics import turns
from model import solve
from assess import project
from tempfile import TemporaryDirectory

def run(key,sample,shape):
    label = next((ROOT/"Project/Next/UI04/Runs").glob("实测"+key+"-*.txt"))
    job = ROOT/"Results/UI01"/label.read_text(encoding="utf-8-sig").strip()
    out = job/"Run/Export"
    cap = load(out/"Capture.npz")
    a = load(ROOT/"Hands/LensLab_Head03/Jobs"/(sample+"-A/rays.npz"))
    with TemporaryDirectory(dir=RUN) as tmp:
        d = read_archive(job/"input.zip",tmp,lambda *args:None)
    valid = cap["valid"]
    assert np.allclose(d["K"],cap["K"]) and np.allclose(d["time"],cap["time"])
    hv = load(out/"Hands.npz")
    idx = d["index"]
    select = hv["valid"] & d["direct"][:,None]
    delta = norm(a["uv"][idx][select]-hv["uv"][select])
    print(sample,len(valid),valid.sum(0),"match_px",np.percentile(delta,[50,90,100]),flush=True)
    if np.percentile(delta,90)>5:
        return dict(status="observations_mismatch")
    x = cap["camera_m"]*100
    _,ref,_ = metric_samples(d,a,valid)
    checks = compatible(shape,d,a,valid)
    mask = valid & np.array(checks)
    summary = dict(samples=len(valid),active=valid.sum(0).tolist(),reliable=ref.sum(0).tolist(),
                   compatible=checks,matchingPx=np.percentile(delta,[50,90,100]).tolist())
    if mask.any():
        # Use the same direct masks; unobserved rows never participate in continuity costs.
        f = dict(valid=mask,secondary=np.zeros_like(mask),camera=np.where(mask[...,None,None],x,a["x"]))
        y = solve(a,None,None,f,None,None,shape)
        assert np.array_equal(x[:,:,0][mask],y[:,:,0][mask])
        for name,z in [("old",x),("new",y)]:
            px = norm(project(z,d["K"])[:,:,4::4]-a["uv"][:,:,4::4])[mask]
            th = turns(z)[mask][:,0]
            summary[name]=dict(thumbIP90=int((th[:,1]>90).sum()),thumbIPPeak=float(th[:,1].max()),
                medianPx=np.median(px,axis=0).tolist(),allPx=np.percentile(px,[50,90]).tolist())
        np.savez_compressed(RUN/(sample+"-transfer.npz"),camera=np.where(mask[...,None,None],y,np.nan),valid=mask)
    print(summary,flush=True)
    return summary

if __name__=="__main__":
    shape=import_profile(RUN/"Stereo/hands.local.json")
    dump(RUN/"cross.json",{tag:run(k,tag,shape) for k,tag in [("01","Phone"),("02","Cup")]})
