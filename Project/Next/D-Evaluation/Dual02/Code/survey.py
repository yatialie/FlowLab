"""Capture 16 actual Unreal game frames per mode. No access to board path in calibration code."""
from pathlib import Path
import sys
L=Path(__file__).resolve().parents[5]/'Hands/LensLab_Dual02'
sys.path.insert(0,str(L/'Scripts'))
from dual import *
for mode in map(int,sys.argv[1:]):
 name='Plate'+str(mode)
 folder=L/'Render'/name; log=L/'Logs'/(name+'.ue.log')
 board=L/'Inputs/board.txt'
 cfg=dict(build=sha(DLL),board=sha(board),mode=mode)
 if (folder/'proof.json').exists():
  assert load(folder/'proof.json')['cfg']==cfg
  continue
 track=OLD/'Reference/Rifle.src'
 args=command(track,mode,3840,False)+['-ReviewFrames',f'-Survey={board}',f'-ReviewRoot={folder.parent}',f'-ReviewGroup={name}','-ReviewStart=0','-ReviewEnd=16','-ReviewStride=1','-BENCHMARK','-FPS=60','-BENCHMARKSECONDS=120','-RenderOffscreen','-unattended',f'-abslog={log}','-ExecCmds=r.AntiAliasingMethod 1,r.AmbientOcclusionLevels 0,r.BloomQuality 0']
 print('BOARD',name,utc(),flush=True)
 run(args,UE.parent)
 facts=[x.split('LogTemp:')[-1] for x in log.read_text(encoding='utf8',errors='ignore').splitlines() if 'DUAL02 CAMERA' in x or 'BOARD tiles=' in x]
 print(facts,flush=True)
 assert len(facts)==2 and len(list(folder.glob('*.jpg')))==16
 save(folder/'proof.json',dict(cfg=cfg,facts=facts,images=[sha(folder/('%06d.jpg'%i))for i in range(16)]))

