"""Derive an explicit controller-only fixture from a synthetic take, never from evaluation data."""
import argparse
import itertools
import json
from pathlib import Path
import shutil
import struct

from contract import inspect, require
from stage import WORK


def fixture(source, tag, masks=False, support_z=None):
    data, _, _, _, hashes = inspect(source)
    out = WORK / 'Synthetic' / tag
    require(out.parent == WORK/'Synthetic' and out.resolve() == out and out.name == tag, 'Use an isolated tag')
    obj = data['object']
    spans = [list(g) for owned,g in itertools.groupby(range(data['frames']), lambda i: bool(obj['owner'][i])) if owned]
    span = max(spans, key=len)
    data['controls']['wait_frames'] = [span[len(span)//2]]
    if support_z is not None:
        data['support'] = dict(normal=[0,0,1], offset_cm=support_z, source='provided')
    out.mkdir(parents=True, exist_ok=False)
    stream = out/'Performance.ahp'
    if masks:
        # Synthetic geometry and masks exercise loss/reacquisition and the two independent hand branches.
        # This intentionally is not a grasp solution, visual reference, or adaptation-quality test.
        data['status'] = 'partial'
        data['reasons'] = ['Synthetic mask, shape, ownership and clock test. No contact claim.']
        data['fps'] = 24000/1001
        obj['shape'] = 'cylinder'
        obj['size_cm'] = [13.25, 13.25, 7.5]
        obj['color'] = [191, 109, 44]
        for i in range(data['frames']):
            phase = min(4, 5*i//data['frames'])
            vis, left, right = phase!=2, phase in (0,1,4), phase in (0,3,4)
            obj['visible'][i] = vis
            data['hands']['L'][i], data['hands']['R'][i] = left, right
            obj['owner'][i] = (None, 'L', None, 'R', 'LR')[phase]
        data['controls']['wait_frames'] = [data['frames']//4, 3*data['frames']//4]
        raw = bytearray(source.with_name(stream.name).read_bytes())
        struct.pack_into('<f', raw, 16, data['fps'])
        stream.write_bytes(raw)
    else:
        shutil.copyfile(source.with_name(stream.name), stream)
    (out/'clip.json').write_text(json.dumps(data, allow_nan=False), 'utf-8')
    (out/'synthetic.json').write_text(json.dumps(dict(source_sha256=hashes, masks=masks)), 'utf-8')
    inspect(out/'clip.json')
    print(out/'clip.json')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('synthetic', type=Path)
    cli.add_argument('tag')
    cli.add_argument('--masks', action='store_true')
    cli.add_argument('--support-z', type=float)
    options = cli.parse_args()
    fixture(options.synthetic, options.tag, options.masks, options.support_z)
