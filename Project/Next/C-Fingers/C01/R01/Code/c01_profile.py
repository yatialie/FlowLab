"""Opt-in research adapter for UI06-style observations. No desktop defaults or profile writes."""
from pathlib import Path
import numpy as np
from take import norm, split
from UI04.palm import world
from shape import import_profile,compatible
from model import solve
from contact import place

def apply(profile, data, a, pair, previous, events, aux, b, mapping, focal, stabilize=False):
    """previous is the untouched UI07 fallback. pair is the UI06 pose before tip/contact refinement."""
    if profile is None:
        return previous,"未选择个人档案"
    if any(x is None for x in (aux,b,mapping,focal)) or not np.isfinite(focal) or focal<=0:
        return previous,"缺少有效的双机对应"
    try:
        shape=import_profile(Path(profile))
        valid=pair["valid"]
        if not np.array_equal(valid,previous["valid"]):
            return previous,"有效手帧有变化"
        if not all(compatible(shape,data,a,valid & ~pair["secondary"])):
            return previous,"左右手样本不足或档案比例不匹配"
        if not np.any(mapping["common"][:,None] & mapping["eligible"] & valid):
            return previous,"没有可用的双机观测"
        if any(not (0<=e["t"]<len(valid) and valid[e["t"],e["h"]] and valid[e["t"],e["k"]]) for e in events):
            return previous,"接触证据超出有效范围"
        guide=solve(a,b,mapping,pair,aux,focal,shape)
        camera=place(guide,events)
        if not (np.isfinite(camera[valid]).all()
                and np.allclose(previous["camera"][:,:,0][valid],camera[:,:,0][valid],atol=1.e-5)
                and np.max(abs(norm(np.diff(split(camera),axis=3))-shape[1])[valid])<.0001):
            return previous,"未通过腕部或固定骨长检查"
        wp=world(camera,data)
        pose=(wp-data["center"][0]) @ data["R"][0] if stabilize else camera
        return {**previous,"camera":camera,"pose":pose,"world":wp,"events":events},"C01.1"
    except (OSError,ValueError,KeyError,IndexError,TypeError,RuntimeError,AssertionError,FloatingPointError,np.linalg.LinAlgError) as exc:
        return previous,"停止个人拟合，保留原解算结果 "+type(exc).__name__
