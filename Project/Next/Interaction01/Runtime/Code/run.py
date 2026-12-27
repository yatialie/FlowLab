"""Run one verified clip with one UE build. Never inspect an active engine's files."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import time

from stage import HERE, PROJECT, RECEIPT, STAGE, WORK, digest, snapshot
from contract import inspect, require
from appearance import prepare


def write(path, payload):
    with path.open('x', encoding='utf-8') as file:
        json.dump(payload, file, ensure_ascii=False, indent=2, allow_nan=False)


def utc():
    return datetime.now(timezone.utc).isoformat()


def launch(a):
    clip = a.clip.resolve(strict=True)
    data, _, _, _, signature = inspect(clip)
    if a.obj:
        appearance, blob = prepare(a.obj, data['object']['size_cm'])
        print('WARNING: OBJ appearance only. Different shapes may float or intersect. Contact uses the original proxy.',
              'Axis scale ratio:', round(appearance['anisotropy'], 4), flush=True)
    build = json.loads(RECEIPT.read_text('utf-8'))
    engine = a.engine.resolve(strict=True)
    current = snapshot()
    require(all(build[k] == v for k, v in current.items()), 'Run build.ps1 to refresh the UE stage')
    require(build['engine'] == json.loads((engine / 'Build/Build.version').read_text('utf-8-sig')),
            'UE version changed; rebuild before playing')
    require(a.width >= 640 and a.width % 32 == 0, 'Use even-pixel 16:9 resolution with width divisible by 32')
    editor = engine / 'Binaries/Win64/UnrealEditor.exe'
    interactive = a.interactive
    if interactive:
        out = WORK / 'Live' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    else:
        require(a.out is not None, 'Choose a fresh output directory')
        out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    mode = 'interactive' if interactive else 'controller' if a.play else 'replay'
    cmd = [str(editor), str(PROJECT), '/Engine/Maps/Entry?game=/Script/InteractionLab.InteractionMode',
           '-game', '-NoSplash', '-NoSteam', '-NoSound', '-NoScreenMessages', '-NoLiveCoding',
           '-NoTextureStreaming', '-windowed', '-ForceRes', f'-ResX={a.width}', f'-ResY={a.width*9//16}',
           f'-InteractionClip={clip}', f'-abslog={out / "Render.log"}', f'-UserDir={out / "User"}']
    if not a.play:
        cmd.append('-InteractionReplay')
    if a.obj:
        display = out/'display.flm'
        display.write_bytes(blob)
        cmd.append(f'-InteractionMesh={display}')
    if not interactive:
        cmd.extend(['-unattended', '-RenderOffscreen', '-NoErrorReport', f'-InteractionProof={out}'])
    if a.exit_after:
        require(interactive and a.exit_after > 0, 'Only interactive smoke tests accept --exit-after')
        cmd.extend(['-unattended', '-RenderOffscreen', '-NoErrorReport', '-BENCHMARK',
                    f'-FPS={data["fps"]:.9f}', f'-BENCHMARKSECONDS={a.exit_after}'])
    tools = {p.name: digest(p) for p in sorted((HERE/'Code').glob('*')) if p.suffix in ('.py', '.ps1')}
    info = dict(version=1, mode=mode, playback='play' if a.play else 'replay',
                fps=data['fps'], frames=data['frames'], status=data['status'], reasons=data.get('reasons', []),
                clip=str(clip), sha256=signature, engine=build, command=cmd, scripts=tools, requested_utc=utc())
    if a.obj:
        info['appearance'] = appearance
    write(out/'input.json', info)
    print(f'START {mode} {data["status"]} {data["frames"]} frames at {data["fps"]} fps, output {out}', flush=True)
    flags = subprocess.CREATE_NO_WINDOW if not interactive or a.exit_after else 0
    before = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=STAGE, creationflags=flags)
    print(f'UE PID {proc.pid}', flush=True)
    result = proc.wait()
    write(out/'exit.json', dict(pid=proc.pid, exit_code=result, exited_utc=utc(), wall_seconds=time.monotonic()-before))
    print(f'EXIT {result}', flush=True)
    require(result == 0, f'UE exited {result}')
    log = (out/'Render.log').read_text('utf-8', errors='replace')
    require('INTERACTION READY ' in log and ': Error:' not in log and 'INTERACTION FAILED ' not in log,
            'Engine did not initialise cleanly. See Render.log')
    require(inspect(clip)[-1] == signature and current == snapshot(), 'Inputs or UE stage changed during playback')
    if a.obj:
        require('INTERACTION APPEARANCE ' in log and digest(display)==appearance['display_sha256'] and
                digest(Path(appearance['path']))==appearance['sha256'], 'Custom mesh not loaded or changed')
    if interactive:
        print(f'Interactive process checked. Logs {out}')
        return
    require('INTERACTION DONE ' in log, 'UE did not finish the recording')
    fps = str(Fraction(str(data['fps'])).limit_denominator(1000000))
    ffmpeg = shutil.which('ffmpeg.exe')
    require(ffmpeg, 'ffmpeg.exe unavailable')
    subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-n', '-framerate', fps,
                    '-i', str(out/'%06d.jpg'), '-an', '-c:v', 'libx264', '-crf', '15', '-preset', 'veryfast',
                    '-threads', '4', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out/'UE.mp4')],
                   check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    from verify import check
    proof = check(out)
    write(out/'verified.json', proof)
    print(json.dumps(proof, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--clip', type=Path, required=True)
    cli.add_argument('--obj', type=Path)
    cli.add_argument('--out', type=Path)
    cli.add_argument('--interactive', action='store_true')
    cli.add_argument('--exit-after', type=float)
    cli.add_argument('--play', action='store_true')
    cli.add_argument('--engine', type=Path, default=Path(r'C:\Program Files\Epic Games\UE_5.9\Engine'))
    cli.add_argument('--width', type=int, default=1600)
    launch(cli.parse_args())
