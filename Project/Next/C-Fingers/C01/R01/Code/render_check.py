"""One additional offscreen pass over the identical saved Manny animation, changing raster sampling only."""
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[6]
sys.path.insert(0,str(root/"Tools/Desktop/UI02"))
import pipeline as stage
from stream import read, digest
import shutil
import numpy as np
source=Path(__file__).resolve().parents[1]/"Runs"/sys.argv[1]/"MannySurface"
out=source.parent/"MannySampling"
out.mkdir(exist_ok=False)
for key in ("editor.csv","input.flm"):
    shutil.copyfile(source/key,out/key)
meta=read(source/"assets.json")
spec=read(source/"take.json")
assert digest(Path(meta["uasset"]))==meta["assetHash"]
stage.COMMON=stage.COMMON+["-ExecCmds=r.ScreenPercentage 100,r.AntiAliasingMethod 1,r.MotionBlurQuality 0"]
print(stage.record(out,spec,meta),flush=True)
original=np.loadtxt(source/"Frames/runtime.csv",delimiter=",")
actual=np.loadtxt(out/"Frames/runtime.csv",delimiter=",")
assert np.allclose(original,actual,atol=1.e-5)
print("Same runtime matrices",abs(actual-original).max())
