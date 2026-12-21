"""Shared retarget pipeline. No UE import, mocap editor or network connection needed."""
from stages import *
def bake(rund,folder,label,fbx=False):
 path=Path(os.environ['LOCALAPPDATA'])/'BlenderPortable/blender-4.5.17-windows-x64/blender.exe'
 if not path.is_file():raise RuntimeError('Blender Portable 4.5 missing')
 env={**os.environ,'BLENDER_USER_RESOURCES':str(R.parents[1]/'BlenderUser'),'PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'4'}
 args=[str(path),'-b','--factory-startup','-t','4','--python-exit-code','1','-P',str(R/'Tools/blender.py'),'--',str(Path(rund)/'animation.npz'),str(Path(folder)/(label+'.blend'))]
 if fbx:args+=['--fbx']
 sp.run(args,check=True,cwd=R,env=env)
def retarget(video,d,folder,title,blender=True,fbx=False,samples=4):
 d=Path(d).resolve();folder=Path(folder).resolve()
 step('sleeve',video,d)
 step('solve',d,'motion')
 step('separate',d,'motion','play')
 step('subcheck',samples,d/'play.npz')
 step('quality',d,'play',title,folder)
 if blender or fbx:bake(d,folder,title,fbx)
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('video');p.add_argument('rundir');p.add_argument('folder');p.add_argument('label')
 p.add_argument('--fbx',action='store_true');p.add_argument('--no-blend',action='store_true')
 a=p.parse_args()
 retarget(a.video,a.rundir,a.folder,a.label,not a.no_blend,a.fbx)