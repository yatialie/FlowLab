"""Personal landmark skeleton in optical cm. No profile is bundled with the source."""
import csv
from pathlib import Path
import numpy as np
import json
import hashlib
from take import RUN, SIX, basis, norm, unit, split, read, dump
from UI04.palm import palm, palms
from UI04.observations import DIGITS, static_hand

VERSION = "C01.1"
KEYS = ["L","R"]

def metric_samples(d,a,valid):
    x = a["x"]
    center = x[:,:,palms].mean(2)
    corrected,used = palm(d,a,dict(xyz=x,valid=valid))
    scale = corrected[:,:,palms,2].mean(2) / center[...,2].clip(1)
    incidence = abs((basis(x)[...,0]*unit(center)).sum(-1))
    reach = np.median(norm(x[:,:,8::4]-x[:,:,:1])/norm(x[:,:,5::4]-x[:,:,:1]).clip(1),2)
    reliable = (valid & a["obs"] & (a["q"]>.68) & used & ~d["missing"][:,None] &
                (incidence>.60) & (reach>1.44) & (scale>.8) & (scale<1.25))
    # Project the landmarks back onto their measured rays before estimating the scale.
    p = (.35*x + .65*a["rays"]/a["rays"][...,2:].clip(.2)*x[...,2:]) * scale[...,None,None]
    return p,reliable,scale

def masked_stats(y,mask):
    data = y[mask & np.isfinite(y)]
    if len(data)<1:
        return [0,None,None,None,None]
    med = np.median(data)
    return [len(data),*np.round(np.percentile(data,[10,50,90]),4).tolist(),
            round(float(np.median(abs(data-med))),4)]

def supports(obs):
    p = split(obs["x"])
    wt = obs["weights"][:,:,1:].reshape(p.shape[:-1])
    qual = (wt>.37) & (obs["similarity"][:,:,1:].reshape(wt.shape)>.62)
    dr = np.diff(p,axis=3)
    cos = abs((unit(dr)*unit(p[:,:,:,:-1]+p[:,:,:,1:])).sum(-1))
    return qual[...,1:] & qual[...,:-1] & (cos<.88)

def calibrate(a,b,m,f,d,folder,allowed=None,stereo=None):
    direct = f["valid"] & ~f["secondary"]
    p,ref,rat = metric_samples(d,a,direct)
    if allowed is not None:
        ref &= allowed[:,None]
    ids = m["aux_id"]
    # Use only B measurements that match the selected foreground hand, not the other actor.
    joined = (m["eligible"] | m["resumed"]) & m["common"][:,None] & b["obs"][ids]
    rel = (p-p[:,:,:1]) @ basis(p)
    roots = rel[:,:,1::4]
    x = b["x"][ids]
    width = norm(p[:,:,5]-p[:,:,17])
    aux_width = norm(x[:,:,5]-x[:,:,17])
    bl = norm(np.diff(split(x),axis=3)) * (width/aux_width.clip(1))[...,None,None]
    al = norm(np.diff(split(p),axis=3))
    am = ref[...,None,None] & supports(a)
    bm = (ref & joined)[...,None,None] & supports(b)[ids]
    template = static_hand()
    profile = dict(schema=VERSION,units="cm",order=list(DIGITS),
                   definition="wrist-local visual landmarks including estimated tips; not measured bones",
                   scale="A palm depth + UI04 surface allowance; B checked at equal MCP span",
                   sides={},source=hashlib.sha256((SIX/"A/obs.npz").read_bytes()).hexdigest())
    rows = []
    if stereo is not None:
        from stereo import spans
        span_data,supported = spans(p,ref,a,b,m,*stereo)
    for h,k in enumerate(KEYS):
        select = ref[:,h]
        if select.sum()<40:
            raise ValueError("没有足够的掌面深度样本，保留通用模型")
        base = np.median(roots[select,h],axis=0)
        # Align the palm convention again after coordinate-wise robust aggregation.
        v = np.zeros((1,2,21,3))
        v[:,:,1::4] = base
        base = base @ basis(v)[0,1]  # already canonical: do not mirror the left thumb twice
        lengths = np.empty((5,3))
        grade = []
        for i,digit in enumerate(DIGITS):
            for j in range(3):
                av,bv = al[:,h,i,j],bl[:,h,i,j]
                ma,mb = am[:,h,i,j],bm[:,h,i,j]
                sa = masked_stats(av,ma)
                sb = masked_stats(bv,mb)
                diff = masked_stats(abs(av-bv),ma&mb)
                if sa[0]<24 or sa[-1]>.18*sa[2]:
                    value = template[1][h,i,j]
                    kind = "template"
                else:
                    value = sa[2]
                    kind = "primary"
                    if sb[0]>=24 and diff[0]>=12 and abs(sb[2]-sa[2])<.12*sa[2] and diff[2]<.15*sa[2]:
                        value = .78*value + .22*sb[2]
                        kind = "paired"
                lengths[i,j] = value
                grade.append(kind)
                rows.append([k,digit,j+1,*sa,*sb,diff[0],diff[2],kind,value])
        span_checks = []
        if stereo is not None:
            for i in range(5):
                values = span_data[supported[:,h,i],h,i]
                raw = lengths[i].sum()
                values = values[(values>.73*raw)&(values<1.4*raw)]
                factor = 1.
                if len(values)>=24:
                    # Permit small amounts of foreshortening and avoid scaling to outliers.
                    ratio = np.percentile(values,60)/raw
                    scatter = np.median(abs(values-np.median(values)))/raw
                    if scatter<.14:
                        factor = np.clip(ratio,1.,1.20)
                span_checks.append(dict(n=len(values),factor=float(factor),median=float(np.median(values)) if len(values) else None))
                lengths[i]*=factor
                for j in range(3):
                    rows[-15+i*3+j][-1] = lengths[i,j]
            print("span",[(v["n"],round(v["factor"],3)) for v in span_checks])
        profile["sides"][k] = dict(stereo=span_checks,roots=base.tolist(),segments=lengths.tolist(),source=grade,
            samples=int(select.sum()),scalePercentiles=np.percentile(rat[select,h],[10,50,90]).tolist(),
            palmSpan=float(norm(base[1]-base[4])),
            rootMAD=np.median(abs(roots[select,h]-base),axis=0).tolist())
        print(k,select.sum(),"MCP span",round(norm(base[1]-base[4]),2),"lengths",lengths.round(2),
              "source", {t:grade.count(t) for t in set(grade)})
    if folder:
        folder.mkdir(exist_ok=True,parents=True)
        dump(folder/"hands.local.json",profile)
        with (folder/"segments.csv").open("w",newline="",encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["hand","finger","segment"]+[f"{v}_{n}" for v in "AB" for n in
                ["n","p10_cm","median_cm","p90_cm","MAD_cm"]]+["joint_n","median_abs_gap_cm","source","fit_cm"])
            writer.writerows(rows)
    return unpack(profile)

def unpack(profile):
    if (profile.get("schema")!=VERSION or profile.get("units")!="cm" or
        profile.get("order")!=list(DIGITS)):
        raise ValueError("档案版本、单位或手指顺序不符")
    roots,lens = [np.array([profile["sides"][k][field] for k in KEYS],float) for field in ("roots","segments")]
    if (roots.shape!=(2,5,3) or lens.shape!=(2,5,3) or not np.isfinite([roots,lens]).all()
        or (lens<.6).any() or (lens>7).any() or (norm(roots)>16).any() or (norm(roots)<1).any()
        or not (roots[:,0,0]<0).all() or not (np.diff(roots[:,1:,2],axis=1)<0).all()):
        raise ValueError("无效的手部档案")
    return roots,lens

def import_profile(file):
    return unpack(json.loads(Path(file).read_text(encoding="utf8")))

def compatible(profile,d,a,valid):
    p,ref,_ = metric_samples(d,a,valid)
    base,lens = profile
    span = norm(p[:,:,5]-p[:,:,17])
    total = norm(np.diff(split(p),axis=3)).sum(-1)
    ok = []
    for h in range(2):
        mask = ref[:,h]
        ok.append(bool(mask.sum()>=12 and abs(np.median(span[mask,h])/norm(base[h,1]-base[h,4])-1)<.12
                       and np.median(abs(np.median(total[mask,h],axis=0)/lens[h].sum(-1)-1))<.15))
    return ok

if __name__=="__main__":
    a,b,m,f,d,aux,old,ev,focal = read()
    calibrate(a,b,m,f,d,RUN)
    calibrate(a,b,m,f,d,RUN/"Stereo",stereo=(aux,focal))
    print("roundtrip",compatible(import_profile(RUN/"hands.local.json"),d,a,f["valid"]&~f["secondary"]))
