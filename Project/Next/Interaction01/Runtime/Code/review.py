"""Make a source / standalone UE inspection sheet from a completed replay. No score data."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

from contract import require
from stage import digest


def review(video, recording, output, indices):
    meta = json.loads((recording/'verified.json').read_text('utf-8'))
    require(meta['mode']=='replay', 'Only original-clock recordings can be compared')
    require(not output.exists(), 'Use a new filename')
    with (recording/'runtime.csv').open(encoding='utf-8-sig') as src:
        rows = list(csv.DictReader(src))
    probe = json.loads(subprocess.check_output(['ffprobe', '-loglevel', 'error', '-select_streams', 'v:0',
               '-show_entries','stream=nb_frames,avg_frame_rate','-of','json', str(video)]))['streams'][0]
    require(int(probe['nb_frames']) == meta['frames'] and
            abs(float(Fraction(probe['avg_frame_rate']))-meta['fps']) < .001, 'Source clock mismatch')
    require(indices == sorted(set(indices)) and 0 <= min(indices) <= max(indices) < meta['frames'], 'Invalid selection')
    streams = [cv2.VideoCapture(str(path)) for path in (video, recording/'UE.mp4')]
    cv2.setNumThreads(1)
    width, height, line = 672, 378, 37
    sheet = np.full((line+len(indices)*(line+height),width*2+6,3), (30,25,20), np.uint8)
    def label(txt, x, y, color=(225,225,225)):
        cv2.putText(sheet, txt, (x,y), cv2.FONT_HERSHEY_SIMPLEX, .57, color, 1, cv2.LINE_AA)
    label('INPUT    /    RGB', 14, 25)
    label('UE 5.9    /    STANDALONE     /     '+meta['status'].upper(), width+22, 25, (174,221,154))
    for idx in range(meta['frames']):
        pair=[reader.read()[1] for reader in streams]
        require(all(frame is not None for frame in pair), f'Failed decoding frame {idx}')
        if idx not in indices:
            continue
        y=line+indices.index(idx)*(height+line)
        for j,frame in enumerate(pair):
            scale = min(width/frame.shape[1], height/frame.shape[0])
            small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            h,w = small.shape[:2]
            x=j*(width+6)+(width-w)//2
            sheet[y+(height-h)//2:y+(height-h)//2+h, x:x+w]=small
        label(f'F{idx:04d}    /    {idx/meta["fps"]:.3f} s', 14, y+height+24)
        label('HANDS   '+('L' if rows[idx]['L']=='1' else '')+('R' if rows[idx]['R']=='1' else '')+
              '     /     OWNER   '+rows[idx]['owner']+'     /     PROP   '+('ON' if rows[idx]['visible']=='1' else 'OFF'),
              width+22, y+height+24, (174,221,154))
    for reader in streams:
        reader.release()
    require(cv2.imwrite(str(output), sheet, [cv2.IMWRITE_JPEG_QUALITY,96]), 'Failed to write sheet')
    output.with_suffix('.json').write_text(json.dumps(dict(source_sha256=digest(video),
        playback_sha256=digest(recording/'UE.mp4'),frames=indices, fps=meta['fps'], status=meta['status'])), 'utf-8')
    print(output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('video', type=Path)
    cli.add_argument('recording', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('frames', type=int, nargs='+')
    a=cli.parse_args()
    review(a.video,a.recording,a.output,a.frames)
