"""Build one isolated UE module, including only the local rig assets it loads."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess

HERE = Path(__file__).resolve().parents[1]
LAB = HERE.parents[3]
WORK = LAB / 'Results/Interaction01/Runtime'
STAGE = WORK / 'Stage'
PROJECT = STAGE / 'InteractionLab.uproject'
DLL = STAGE / 'Binaries/Win64/UnrealEditor-InteractionLab.dll'
RECEIPT = WORK / 'build.json'
ASSETS = ('M_Cuff04', 'M_Measure', 'M_Nail04', 'M_Skin04', 'SK_Contour8', 'SK_Contour8_Skeleton')


def digest(file):
    with file.open('rb') as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def inputs():
    files = {PROJECT.name: HERE / PROJECT.name}
    for folder in ('Config', 'Source'):
        for file in sorted((HERE / folder).rglob('*')):
            if file.suffix in ('.cs', '.h', '.cpp', '.ini'):
                files[file.relative_to(HERE).as_posix()] = file
    for name in ASSETS:
        rel = f'Content/Watch/{name}.uasset'
        files[rel] = LAB / 'Hands/AutoHands8/NightShift' / rel
    return files


def snapshot():
    files = inputs()
    staged = {rel: digest(STAGE / rel) for rel in files}
    if staged != {rel: digest(src) for rel, src in files.items()}:
        raise ValueError('Staged sources do not match the working files. Run build.ps1.')
    return {'staged': staged, 'dll_sha256': digest(DLL)}


def build(engine):
    files = inputs()
    if STAGE.resolve() != STAGE:
        raise ValueError('The isolated build path must not redirect elsewhere.')
    for rel, src in files.items():
        dst = STAGE / rel
        if dst.resolve() != dst:
            raise ValueError(f'Unexpected redirect: {rel}')
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or digest(src) != digest(dst):
            shutil.copy2(src, dst)
    unexpected = [p for p in (STAGE / 'Source').rglob('*')
                  if p.is_file() and p.relative_to(STAGE).as_posix() not in files]
    if unexpected:
        raise ValueError(f'Unexpected build sources: {unexpected}')
    dotnet = engine / 'Binaries/ThirdParty/DotNet/10.0/win-x64/dotnet.exe'
    ubt = engine / 'Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll'
    # Preserve caller-configured UE_SDKS_ROOT; no machine-specific SDK path.
    env = os.environ.copy()
    subprocess.run([dotnet, ubt, 'InteractionLabEditor', 'Win64', 'Development',
                    f'-Project={PROJECT}', '-MaxParallelActions=3', '-NoHotReload', '-NoXGE',
                    '-WaitMutex', f'-Log={WORK / "build.log"}'],
                   check=True, cwd=ubt.parent, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    proof = snapshot()
    proof['engine'] = json.loads((engine / 'Build/Build.version').read_text('utf-8-sig'))
    RECEIPT.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(f'Ready {DLL} {proof["dll_sha256"]}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--engine', type=Path, required=True)
    build(cli.parse_args().engine)
