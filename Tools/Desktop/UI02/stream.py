"""Only serialize source poses here. Target reference pose, IK and track creation live inside UE."""
import hashlib
import json
import struct
from fractions import Fraction
from pathlib import Path
import numpy as np

LAB = Path(__file__).resolve().parents[3]
ROOT = LAB / 'UE_UI02'
PROJECT = ROOT / 'FlowBridge.uproject'
ENGINE = Path('C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64')
TOOL = ENGINE / 'UnrealEditor-Cmd.exe'
EDITOR = ENGINE / 'UnrealEditor.exe'


def digest(file):
    result = hashlib.sha256()
    with file.open('rb') as reader:
        for data in iter(lambda: reader.read(1 << 20), b''):
            result.update(data)
    return result.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data):
    tmp = path.with_suffix('.writing')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(path)


def pack(folder, source, mode, uid):
    hands = mode == 'hands'
    if hands:
        summary=read(source/'summary.json')
        frames=summary['frames']
        rate=Fraction(float(summary['fps'])).limit_denominator(100100)
        with np.load(source/'Hands.npz',allow_pickle=False) as d:
            valid=d['valid']
            flags=np.where(valid, np.where(d['obs'],2,1),0)
            # The paired solver is already calibrated in metres. The shorter Contour8
            # preview bones would make Manny compensate the hand size twice.
            metric=d['xyz'].astype(float)*100 if summary.get('pair') else None
        if not valid.any():
            raise ValueError('没有可重定向的手部轨迹。')
        if metric is not None:
            points=metric
            import sys
            sys.path.insert(0,str(LAB/'Tools/Desktop'))
            from UI06.manny import fit_origin
            eye_delta=fit_origin(points,valid)
            points[...,2]+=eye_delta
        else:
            with np.load(source/'RigTargets.npz',allow_pickle=False) as d:
                points=d['cm'].copy()
                assert str(d['side'])=='left,right'
        assert points.shape==(frames,2,21,3)
        points[~valid]=0
        ahp=source/'Performance.ahp'
        with ahp.open('rb') as f:
            magic,version,n,bones=struct.unpack('<4siii',f.read(16))
            assert (magic,version,n,bones)==(b'AHP1',1,frames,66)
            f.seek(32)
            names=[f.read(32).rstrip(b'\0').decode('ascii') for _ in range(bones)]
            raw=np.fromfile(f,dtype='<f4').reshape(frames,1+bones*7)
        poles=raw[:,1:].reshape(frames,bones,7)[:,[names.index('forearm_L'),names.index('forearm_R')],3:]
        data=np.concatenate((flags[...,None],points.reshape(frames,2,63),poles),axis=2).reshape(frames,136)
        support={'tracked':valid.sum(0).tolist(),'direct':(flags==2).sum(0).tolist(),
                 'fov':float(summary['camera']['fov']),'aspect':summary['width']/summary['height'],
                 'inputMotion':digest(ahp)}
        if metric is not None:
            support.update(jointSource='phone-metric',jointHash=digest(source/'Hands.npz'),eyeDeltaCm=eye_delta)
        prefix=np.empty(0)
    else:
        rate=Fraction(30,1)
        with np.load(source,allow_pickle=False) as d:
            body=str(d['body_reference'].item()) if 'body_reference' in d else 'male'
            data=np.column_stack((d['trans'],d['poses'].reshape(-1,156)))
        frames=len(data)
        if body not in ('male','female'):raise ValueError('全身一键流程需要已安装的男或女体型。')
        prefix=np.load(LAB/'Official/Tools'/(body+'-reference.npy'),allow_pickle=False)
        assert prefix.shape==(52,3)
        support={'reference':body,'inputMotion':digest(source),'aspect':16/9}
    if frames<2 or not np.isfinite(data).all() or not np.isfinite(prefix).all():
        raise ValueError('输入动作过短或包含无效关节。')
    name=('Hands_' if hands else 'Body_')+uid[:12]
    folder.mkdir(parents=True,exist_ok=True)
    binary=folder/'input.flm'
    with binary.open('wb') as f:
        f.write(struct.pack('<iiiii',0x324c4646,1 if hands else 2,frames,rate.numerator,rate.denominator))
        prefix.astype('<f4').tofile(f)
        data.astype('<f4').tofile(f)
    spec=dict(mode=mode,frames=frames,rate=[rate.numerator,rate.denominator],fps=float(rate),
              name=name,base='/Game/FlowLab/'+('Hands/' if hands else 'Body/')+name,
              stream=digest(binary),**support)
    save(folder/'take.json',spec)
    return spec
