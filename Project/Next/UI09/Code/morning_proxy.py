"""Local scene reference proxies. Reads an existing delivery, never changes it."""
import argparse
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import time

from morning import BASE, TARGET, rows

DEST=BASE/'Results/WorkflowReferences/Morning59'
FPS=60


def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for x in iter(lambda:f.read(2**20),b''):
            h.update(x)
    return h.hexdigest()


def load(path):
    return json.loads(path.read_text('utf-8-sig'))


def probe(path,count=False):
    args=['ffprobe','-v','error','-threads','2']
    if count:
        args.append('-count_frames')
    args.extend(['-show_entries','stream=codec_type,width,height,codec_name,avg_frame_rate,nb_frames,nb_read_frames,start_time,duration:chapter=id,start_time,end_time','-of','json',str(path)])
    return json.loads(subprocess.check_output(args))


def points(package):
    src=package/'录像/清晨全程.mp4'
    reference=load(package/'实测/录像核验.json')[src.name]
    if digest(src)!=reference['sha256'] or src.stat().st_size!=reference['bytes']:
        raise ValueError('Changed source movie')
    clock=rows(package/'实测/全44场时间.csv')
    index=probe(src)
    video,=[s for s in index['streams'] if s['codec_type']=='video']
    if int(video['nb_frames'])!=reference['frames'] or float(video['start_time'])!=0 or Fraction(video['avg_frame_rate'])!=FPS:
        raise ValueError('Unexpected source clock')
    if len(clock)!=44 or len(index['chapters'])!=44:
        raise ValueError('Incomplete chapters')
    starts=[]
    for i,(entry,chapter) in enumerate(zip(clock,index['chapters']),1):
        n=round(Decimal(entry['秒'])*FPS)
        if int(entry['场次'])!=i or n!=round(Decimal(chapter['start_time'])*FPS):
            raise ValueError('Scene clock mismatch')
        if i>1 and n!=round(Decimal(index['chapters'][i-2]['end_time'])*FPS):
            raise ValueError('Gap in chapter clock')
        starts.append(n)
    starts.append(int(video['nb_frames']))
    if starts[0]!=0 or sorted(set(starts))!=starts:
        raise ValueError('Overlapping chapters')
    return src,reference,starts


def create(package):
    src,reference,starts=points(package)
    DEST.mkdir(parents=True,exist_ok=False)
    launch=time.perf_counter()
    forced=','.join(f'{n/FPS:.8f}' for n in starts[1:-1])
    frames=','.join(map(str,starts[1:-1]))
    # All chapters are on the original 60 Hz grid. No B-frame reordering,
    # no audio or subtitle tracks, and no packet reuse across boundaries.
    args=['ffmpeg','-v','error','-nostdin','-n','-threads','2','-i',str(src),
          '-map','0:v:0','-map_chapters','-1','-map_metadata','-1','-an','-sn','-dn',
          '-filter_threads','1','-vf','scale=960:540:flags=bilinear,setsar=1',
          '-c:v','libx264','-threads','3','-preset','superfast','-crf','26',
          '-g','90','-keyint_min','1','-sc_threshold','0','-bf','0',
          '-pix_fmt','yuv420p','-fps_mode','passthrough','-force_key_frames',forced,
          '-f','segment','-segment_format','mp4','-segment_format_options','movflags=+faststart',
          '-segment_frames',frames,'-segment_start_number','1','-reset_timestamps','1',
          str(DEST/'Scene%02d.mp4')]
    subprocess.run(args,check=True,creationflags=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
    record=dict(sourceSha256=reference['sha256'],fps=FPS,sourceFrames=starts[-1],
                mapping='sourceFrame = startFrame + localFrame; bounds [startFrame, stopFrame)',
                encodeSeconds=round(time.perf_counter()-launch,3),scenes=[])
    for i,(first,end) in enumerate(zip(starts,starts[1:]),1):
        f=DEST/f'Scene{i:02d}.mp4'
        record['scenes'].append(dict(scene=f'{i:02d}',file=f.name,startFrame=first,stopFrame=end,
                  frames=end-first,startSeconds=first/FPS,bytes=f.stat().st_size,sha256=digest(f)))
    verify(record,True)
    with (DEST/'mapping.json').open('x',encoding='utf-8') as f:
        json.dump(record,f,indent=2)


def verify(record,decode=False):
    if len(record['scenes'])!=44 or len(list(DEST.glob('Scene*.mp4')))!=44:
        raise ValueError('Wrong number of clips')
    start=0
    for i,row in enumerate(record['scenes'],1):
        file=DEST/f'Scene{i:02d}.mp4'
        if file.name!=row['file'] or row['startFrame']!=start or row['frames']!=row['stopFrame']-start:
            raise ValueError(f'Noncontinuous mapping at {file.name}')
        start=row['stopFrame']
        if digest(file)!=row['sha256']:
            raise ValueError(f'File changed {file}')
        if decode:
            data=probe(file,True)
            s,=data['streams']
            if (s['codec_type']!='video' or s['codec_name']!='h264' or data['chapters']
                or (s['width'],s['height'])!=(960,540) or Fraction(s['avg_frame_rate'])!=FPS
                or float(s['start_time'])!=0 or int(s['nb_read_frames'])!=row['frames']
                or int(s['nb_frames'])!=row['frames'] or abs(float(s['duration'])-row['frames']/FPS)>.001):
                raise ValueError(f'Clock or format mismatch {file.name}: {data}')
    if start!=record['sourceFrames']:
        raise ValueError('Duration mismatch')
    print('Validated',len(record['scenes']),'scenes,',start,'frames,',
          round(sum(row['bytes'] for row in record['scenes'])/2**20,1),'MiB')


def attach(record, exceptions):
    """The local summaries are editorial data. Never replace changed records."""
    raw=TARGET.read_bytes()
    data=json.loads(raw.decode('utf-8-sig'))
    refs={r['scene']:r for r in record['scenes']}
    if len(data['requirements'])!=len(refs):
        raise ValueError('Incomplete requirement set')
    notes=dict(item.split('=',1) for item in exceptions)
    count=0
    for item in data['requirements']:
        code=item['scene'].split(' · ')[0]
        row=refs[code]
        target=(DEST/row['file']).relative_to(BASE).as_posix()
        for act in item['actions']:
            if not act['id'].startswith(f'morning-{code}-') or act['evidence']:
                raise ValueError('Unexpected action or existing evidence')
            note=notes.pop(act['id'],'')
            if note:
                act['input']+=' '+note
            descriptor=dict(id=f'morning-{code}-reference',kind='report',group='morning-'+code,
                            title=f'第{code}场 · 原有UE试玩参考',path=target,fps=FPS,reference=True,
                            frames=row['frames'],duration=row['frames']/FPS,
                            note='原有场次参考，静音。整场范围不等于动作起止。'+note)
            act['evidence']=[descriptor]
            count+=1
    if notes:
        raise ValueError('Unknown action id in supplied notes')
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    with tempfile.NamedTemporaryFile(mode='wb',dir=TARGET.parent,prefix='morning-',suffix='.tmp',delete=False) as f:
        f.write(payload)
        tmp=Path(f.name)
    try:
        if TARGET.read_bytes()!=raw:
            raise RuntimeError('Import changed while preparing references')
        tmp.replace(TARGET)
    finally:
        tmp.unlink(missing_ok=True)
    print('Attached report-only scene proxies to',count,'existing actions')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--make',type=Path,help='Existing completed game delivery')
    p.add_argument('--decode',action='store_true')
    p.add_argument('--attach',action='store_true',help='Attach verified report proxies to an initial local import')
    p.add_argument('--note',action='append',default=[],help='Local branch disclaimer as action-id=text')
    args=p.parse_args()
    if args.make:
        create(args.make)
    if not args.make or args.attach:
        manifest=load(DEST/'mapping.json')
        verify(manifest,args.decode)
        if args.attach:
            attach(manifest, args.note)
