"""Validate the local video, clock and isolated 8.2 worker products before use."""
import hashlib
import json
import struct
import subprocess
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    check = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            check.update(block)
    return check.hexdigest()


def require(test, reason):
    if not test:
        raise ValueError(reason)


def load_view(base, view, root):
    video = (base / view['video']).resolve()
    require(video.parent == base and video.name == view['video'], 'Video must be in job directory')
    digest = sha(video)
    run = read(root/'run.json')
    slots = list((root/'UserRuns').glob('Near-*/Export'))
    require(len(slots) == 1, 'Exactly one export per view is required')
    folder = slots[0]
    task = folder.parent
    meta = read(task/'input.json')
    sig = read(task/'input-rgb.json')
    measured = read(folder/'measured.json')
    require(run['exit'] == 0 and run['fresh'] and run['config']['preset'] == 'near'
            and run['frames_from_start'] is None and not meta['normalized'],
            'Need a fresh, uncut and constant-rate 8.2 task')
    require(sha(root/'input.mp4') == digest == run['input_sha256'] == run['source_sha256']
            == meta['hash'] == sig['sha256'] == measured['sha256'], 'Video signatures disagree')
    require(run['config']['quality'] == meta['quality'] == sig['quality'] == measured['quality'],
            'Quality disagreement')
    require(meta['quality']=='full' and str(meta['build']).startswith('8.2 ')
            and run['config']['fov']==sig['cameraOverride']==measured['cameraOverride']==view.get('hfov'),
            '8.2 preset or camera override mismatch')
    ahp = folder/'Performance.ahp'
    with ahp.open('rb') as stream:
        magic, version, n, bones, fps, fov, aspect, _ = struct.unpack('<4siiiffff',stream.read(32))
        require(magic == b'AHP1' and version == 1 and n == meta['frames'] and bones == 66,
                'Unexpected AHP1 header')
        names = [stream.read(32).rstrip(b'\0') for _ in range(bones)]
        require(names[0] == b'wrist_R' and names[33] == b'wrist_L', 'Unexpected AHP1 rig')
        frame_data = np.frombuffer(stream.read(), '<f4').reshape(n,1+7*bones)
        require(np.isfinite(frame_data).all(), 'Non-finite AHP1')
        quats=frame_data[:,1:].reshape(n,bones,7)[:,:,3:]
        require(np.max(np.abs(np.linalg.norm(quats,axis=2)-1.))<1.e-4, 'AHP1 quaternion mismatch')
    with np.load(folder/'Hands.npz', allow_pickle=False) as pack:
        data = {k:pack[k] for k in ('fps','size','focal','uv','xyz','obs','valid','touch','cuts')}
    w,h = [int(j) for j in data['size']]
    require((w,h) == (meta['width'],meta['height']) and abs(w/h-aspect)<1e-4, 'Wrong frame size')
    require(data['uv'].shape == (n,2,21,2) and data['xyz'].shape == (n,2,21,3)
            and data['valid'].shape == (n,2) and data['obs'].shape == (n,2)
            and not (data['obs'] & ~data['valid']).any(), 'Invalid 8.2 coverage')
    require(all(np.isfinite(data[k][data['valid']]).all() for k in ('uv','xyz')), 'Invalid coordinates')
    require(min(n,fps)>0 and all(abs(float(k)-fps)<1e-4 for k in
            (data['fps'],meta['fps'],measured['fps'])), 'Clock disagreement')
    pts = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                  '-show_entries','packet=pts_time','-of','csv=p=0',str(video)], text=True)
    clock = np.sort([float(row.split(',')[0]) for row in pts.splitlines() if row.strip()])
    require(len(clock)==n and np.max(abs((clock-clock[0])*fps-np.arange(n)))<.02,
            'Presentation timestamps disagree with 8.2')
    x,y,r,b = view['roi']
    require(min(x,y)>=0 and min(r,b)>=6 and x+r<=w and y+b<=h, 'Invalid first-frame ROI')
    hfov = float(view.get('hfov', fov))
    require(10<=hfov<=155 and abs(hfov-fov)<.05 and abs(measured['camera']-fov)<.05,
            'Invalid horizontal FOV')
    focal = .5*w/np.tan(np.deg2rad(.5*hfov))
    T,R = np.zeros(3),np.eye(3)
    if 'pose' in view:
        pose = np.asarray(view['pose'],float)
        require(pose.shape==(7,) and np.isfinite(pose).all() and abs(np.linalg.norm(pose[3:])-1)<.005,
                'Invalid camera pose')
        T,R = pose[:3], Rotation.from_quat(pose[3:]).as_matrix()
    data.update(clock_start=float(clock[0]),video=video,roi=view['roi'],n=n,fps=float(data['fps']),F=focal,T=T,R=R,
                calibrated='pose' in view and 'hfov' in view,
                signature={'video':digest,'ahp':sha(ahp),'hands':sha(folder/'Hands.npz'),
                'engine':run['engine'],'worker':run['worker'],'hfov':hfov})
    return data


def load(job, hands):
    spec = read(job)
    require(spec['version']==1 and len(spec['views']) in (1,2), 'Expected one or two views')
    geom = spec['source']
    size = np.asarray(geom['size_cm'],float)
    require(geom['shape'] in ('box','cylinder') and size.shape==(3,)
            and np.isfinite(size).all() and np.min(size)>0, 'Invalid source geometry')
    views = [load_view(job.resolve().parent,b,hands/str(i)) for i,b in enumerate(spec['views'])]
    stereo = len(views)==2
    if stereo:
        a,b=views
        require(a['n']==b['n'] and abs(a['fps']-b['fps'])<1e-5 and
                abs(a['clock_start']-b['clock_start'])<.02/a['fps']
                and a['signature']['video']!=b['signature']['video'], 'Unsynchronized or duplicate cameras')
        require(all('pose' in v and 'hfov' in v for v in spec['views'])
                and np.linalg.norm(a['T']-b['T'])>.1, 'Stereo requires distinct calibrated views')
    else:
        views[0].update(R=np.eye(3), T=np.zeros(3))
    return views,size,geom['shape']
