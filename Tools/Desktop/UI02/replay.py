"""Re-open a saved UE map in a clean process, without inference, asset creation or rewriting the original proof."""
import os
import re
from pipeline import *


def check_again(key):
    assert re.fullmatch('[a-f0-9]{32}',key)
    task=LAB/'Results/UI02'/key
    out=task/'Manny'
    spec,meta=read(out/'take.json'),read(out/'complete.json')
    assert digest(Path(meta['uasset']))==meta['assetHash']
    dest=task/'Replay'
    dest.mkdir(exist_ok=False)
    (dest/'editor.csv').write_bytes((out/'editor.csv').read_bytes())
    (dest/'input.flm').write_bytes((out/'input.flm').read_bytes())
    stats=record(dest,spec,meta)
    if spec['mode']=='hands':
        source=next(task.glob('UserRuns/*/Export'))
        video=Path(read(source.parent/'input.json')['prepared'])
    else:
        source=None
        video=task/'Solve/input/input_30fps.mp4'
    stats.update(compare(dest,spec,video,meta['sourceStart'],source))
    save(dest/'final.json',dict(stats,asset=meta['asset'],mapHash=digest(Path(meta['mapFile']))))
    print(stats,flush=True)

for task in sys.argv[1:]:check_again(task)
