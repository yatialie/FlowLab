"""Run the desktop 8.2 worker in a fresh task folder on a single RGB file."""
import argparse, os, json, shutil, subprocess, sys, time
from pathlib import Path
from extract import checksum

LAB = Path(__file__).resolve().parents[5]


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('rgb', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--frames', type=int)
    p.add_argument('--fov', type=float)
    p.add_argument('--quality', choices=['fast','full'], default='full')
    a = p.parse_args()
    dest = a.out.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    video = dest/'input.mp4'
    if a.frames:
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(a.rgb),'-map','0:v:0','-an',
                        '-frames:v',str(a.frames),'-c:v','libx264','-threads','4','-preset','ultrafast',
                        '-crf','0',str(video)],check=True)
    else:
        shutil.copyfile(a.rgb, video)
    config = dict(mode='hands',ext='.mp4',quality=a.quality,movie=False,preset='near',fov=a.fov)
    (dest/'task.json').write_text(json.dumps(config),encoding='utf-8')
    env = {k:v for k,v in os.environ.items() if not k.startswith(('FLOWHMR_','FLOWLAB_')) and k!='PYTHONPATH'}
    env.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1',AUTO_DEVICE='cpu')
    worker = LAB/'Tools/Desktop/UI01/worker.py'
    hands = LAB/'Hands/AutoHands8'
    facts = dict(source=str(a.rgb.resolve()),source_sha256=checksum(a.rgb), input_sha256=checksum(video),
                 frames_from_start=a.frames, engine=checksum(hands/'Tools/near_game82.py'),worker=checksum(worker),
                 config=config, command=sys.argv, fresh=True)
    t = time.perf_counter()
    with (dest/'recognition.log').open('xb') as log:
        result=subprocess.run([sys.executable,'-B','-u',str(worker),str(dest)],cwd=hands,env=env,
                              stdout=log,stderr=subprocess.STDOUT)
    facts.update(seconds=time.perf_counter()-t,elapsed=time.perf_counter()-start,exit=result.returncode)
    (dest/'run.json').write_text(json.dumps(facts,indent=2),encoding='utf-8')
    print(facts)
    result.check_returncode()


if __name__ == '__main__':
    run()
