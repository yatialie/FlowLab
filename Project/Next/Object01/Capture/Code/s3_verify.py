"""Check source identities and the physical clock. Does not read any UE reference."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from extract import checksum
from audit import export_folder


def read(p):
    return json.loads(p.read_text('utf-8-sig'))


def percentiles(x):
    values=np.asarray(x)
    values=values[np.isfinite(values)]
    if not len(values):
        return None
    return dict(zip(['median','p90','max'],np.percentile(values,[50,90,100]).round(5).tolist()))


def verify(jobs,calibration,rim,pair):
    summary=read(pair/'summary.json')
    n,fps=summary['frames'],summary['fps']
    data=np.load(pair/'rays.npz',allow_pickle=False)
    raw_camera=read(calibration/'cameras.json')
    stats=dict(calibration=str(calibration),calibration_sha256=checksum(calibration/'cameras.json'),
               frames=n,fps=fps,rim=read(rim/'summary.json'))
    for cam,job in zip('AB',jobs):
        version=read(job/'run.json')
        check=read(job/'check.json')
        assert version['exit']==0 and version['fresh']
        assert check['frames']==n and abs(check['fps']-fps)<.0001
        assert checksum(Path(version['source']))==version['source_sha256']==checksum(job/'input.mp4')
        live=summary['view_'+cam.lower()]
        folder=export_folder(job)
        assert checksum(folder/'Hands.npz')==live['Hands.npz']
        for f,digest in check['artifacts'].items():
            assert digest==checksum(folder/f)
        assert abs(check['horizontal_fov']-version['config']['fov'])<.0002
        eyes=np.genfromtxt(calibration/(cam+'.csv'),delimiter=',',skip_header=1)
        assert len(eyes)==n and np.isfinite(eyes).all()
        assert np.max(abs(eyes[:,8]-check['horizontal_fov']))<.0002
        optical=read(folder/'optics.json')
        assert abs(float(optical['fov'])-check['horizontal_fov'])<.0002
        focal=float(np.load(folder/'Hands.npz',allow_pickle=False)['focal'])
        original=raw_camera['cameras'][cam]
        expected=float(original['K'][0][0])
        if abs(expected-focal)>.01:
            raise ValueError('The measured and recognized lens focal lengths do not agree')
        detector={}
        for tag in ('ahead','return'):
            evidence=np.load(folder.parent/(tag+'.npz'),allow_pickle=False)
            cfg=json.loads(str(evidence['config']))
            assert cfg['sha']==check['input_sha256'] and int(evidence['n'])==n
            assert abs(cfg['fov']-check['horizontal_fov'])<.0002
            detector[tag]=dict(used_hfov_deg=cfg['fov'],focal_px=float(evidence['focal']),
                              elapsed_detection_s=float(evidence['seconds']))
            assert abs(float(evidence['focal'])-expected)<.01
        trk=read(rim/cam/'track.json')
        assert trk['sha256']==check['input_sha256']==live['input.mp4']
        assert trk['calibration_sha256']==checksum(calibration/(cam+'.csv'))==live[cam+'.csv']
        assert checksum(rim/cam/'track.csv')==live['track.csv']
        stats[cam]=dict(frames=n,fps=fps,source_sha256=version['input_sha256'],
                        seconds=version['seconds'],max_pts_delta_ms=check['max_pts_delta_ms'],
                        fov=check['horizontal_fov'],roi=trk['roi'],states=check['states'],detector=detector,
                        calibration_hfov_deg=original['hfov'],calibration_focal_px=expected,
                        used_hfov_deg=optical['fov'],used_focal_px=focal,
                        input_path=version['source'],input_command=version['command'],
                        check_sha256=checksum(job/'check.json'),calibration_table_sha256=trk['calibration_sha256'],
                        track_sha256=check['artifacts']['Performance.ahp'])
    assert summary['circle_sha256']==checksum(rim/'circle.csv')
    for file,sha in summary['artifacts'].items():
        assert checksum(pair/file)==sha
    for file,sha in summary['algorithms'].items():
        assert checksum(Path(__file__).with_name(file))==sha
    assert read(rim/'summary.json')['algorithm']==checksum(Path(__file__).with_name('rim.py'))
    with (pair/'series.csv').open(encoding='ascii',newline='') as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==n and np.max(abs(data['time']-np.arange(n)/fps))<.0001
    for i,row in enumerate(rows):
        assert int(row['frame'])==i and abs(float(row['time_s'])-i/fps)<.0001
        assert int(row['paired_joints'])==np.isfinite(data['joints_cm'][i,:,0]).sum()
        assert row['object_ray_gap_cm']==''
        if row['object_source']=='missing':
            assert all(row[k]=='' for k in ['object_x_cm','object_y_cm','object_z_cm','support_gap_cm'])
        if row['wrist_source']=='missing':
            assert all(row[k]=='' for k in ['wrist_x_cm','wrist_y_cm','wrist_z_cm'])
    notes=[(i,event) for i,row in enumerate(rows) for event in row['events'].split('|') if event]
    assert [list(x) for x in notes]==summary['events']
    stats['events']=notes
    stats['stable_air']=summary['stable_air']
    stats['summary_sha256']=checksum(pair/'summary.json')
    delta=np.array([[float(row[k]) if row[k] else np.nan for k in ['dx','dy','dz']] for row in rows])
    stats['vertical_delta_cm']=percentiles(delta[:,2])
    stats['return_distance_cm']=float(np.linalg.norm(delta[-1])) if np.isfinite(delta[-1]).all() else None
    stats['wrist_ray_gap_cm']=percentiles(data['hand_ray_gap_cm'][:,0])
    for h,c in enumerate('AB'):
        stats[c]['median_edge_distance_px']=percentiles(data['rim_edge_error_px'][:,h])
    return stats


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['job_a','job_b','calibration','rim','pair']:
        p.add_argument(name,type=Path)
    p.add_argument('--save',type=Path)
    args=p.parse_args()
    facts=verify([args.job_a,args.job_b],args.calibration,args.rim,args.pair)
    payload=json.dumps(facts,indent=2,allow_nan=False)
    if args.save:
        with args.save.open('x',encoding='utf-8') as f:
            f.write(payload)
    print(payload)
