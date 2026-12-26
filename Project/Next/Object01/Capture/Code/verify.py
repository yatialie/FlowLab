"""Recheck frozen recognition output hashes and visual clocks; no model or UE launch."""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np

from audit import export_folder
from events import pack
from extract import checksum


def load(p):
    return json.loads(p.read_text('utf-8-sig'))


def raw_digest(path,n):
    return subprocess.check_output(['ffmpeg','-v','error','-threads','3','-i',str(path),'-map','0:v:0',
           '-frames:v',str(n),'-an','-c:v','rawvideo','-threads','2','-f','hash','-hash','sha256','-']).decode().strip()


def verify(root, cameras):
    code=Path(__file__).resolve().parent
    result={}
    for tag in cameras:
        job=root/('S1-'+tag)
        meta=load(job/'run.json')
        report=load(job/'check.json')
        folder=export_folder(job)
        rgb=job/'input.mp4'
        src=Path(meta['source'])
        assert report['source_sha256']==meta['source_sha256']==checksum(src)
        assert report['input_sha256']==meta['input_sha256']==checksum(rgb)
        assert meta['fresh'] and meta['exit']==0
        for name,digest in report['artifacts'].items():
            assert checksum(folder/name)==digest
        with (job/'timeline.csv').open(encoding='ascii') as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==report['frames']
        assert all(int(x['frame'])==i for i,x in enumerate(rows))
        for filename in ['ahead.npz','return.npz']:
            d=np.load(folder.parent/filename,allow_pickle=False)
            assert json.loads(str(d['config']))['sha']==meta['input_sha256']
            assert int(d['n'])==report['frames']
        stats=dict(frames=report['frames'],right=[sum(r['right']==v for r in rows)
                   for v in ['detected','inferred','missing']],max_pts_delta_ms=report['max_pts_delta_ms'])
        if meta['frames_from_start']:
            n=meta['frames_from_start']
            assert n==report['frames']
            stats['decoded_pixels_sha256']=raw_digest(src,n)
            assert stats['decoded_pixels_sha256']==raw_digest(rgb,n)
        else:
            assert report['source_sha256']==report['input_sha256']
            track=root/f'S1-{tag}-T6'
            assert checksum(code/'track.py')==load(track/'track.json')['algorithm']
            expected=load(job/'events.json')
            current=pack(job,folder,track,expected['summary']['side'])
            for info in (expected,current):
                info['summary'].pop('seconds')
            assert expected==json.loads(json.dumps(current,allow_nan=False))
            stats['grip']=current['summary']['grip']
            stats['track_sha']=checksum(track/'track.csv')
        result[tag]=stats
    for tag in ['AB','AC','BC']:
        if not set(tag).issubset(cameras):
            continue
        info=load(root/f'S1-{tag}'/'summary.json')
        assert info['algorithm']==checksum(code/'pair.py')
        for c,key in zip(tag,['view_a','view_b']):
            assert info[key]['track.csv']==result[c]['track_sha']
            assert info[key]['Hands.npz']==checksum(export_folder(root/('S1-'+c))/'Hands.npz')
        result[tag]={k:info[k] for k in ('both_direct','any_direct','grip','high_center_candidates')}
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--cameras',nargs='+',default=['A','B','C','Torch'])
    p.add_argument('--save',type=Path)
    a=p.parse_args()
    doc=json.dumps(verify(a.root,a.cameras),indent=2)
    print(doc)
    if a.save:
        with a.save.open('x',encoding='utf-8') as f:
            f.write(doc)
