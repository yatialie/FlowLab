"""Launch only a known saved FlowBridge take from the trusted desktop page."""
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

LAB=Path(__file__).resolve().parents[3]
PROJECT=LAB/'UE_UI02/FlowBridge.uproject'
EDITOR=Path('C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')

def install(window,port,backend):
    def open_flow_take(key):
        url=urlsplit(window.get_current_url() or '')
        if (backend.closed.is_set() or (url.scheme,url.netloc)!=('http',f'127.0.0.1:{port}')
                or not isinstance(key,str) or not re.fullmatch('[0-9a-f]{32}',key)):
            return None
        try:
            record=LAB/'Results/UI03'/key/'task.json'
            if not record.is_file():record=LAB/'Results/UI02'/key/'task.json'
            task=json.loads(record.read_text(encoding='utf-8'))
            mode='Hands' if task['mode']=='hands' else 'Body'
            name=mode+'_'+key[:12]
            base=f'/Game/FlowLab/{mode}/{name}/'
            asset=base+'A_'+name
            level=base+'L_'+name
            file=PROJECT.parent/'Content'/(asset[6:]+'.uasset')
            if not file.is_file() or task.get('asset')!=asset:
                return {'error':'未找到该任务的 UE 动画。'}
            env={k:v for k,v in os.environ.items() if not k.startswith(('FLOWHMR_', 'FLOWLAB_')) and k!='PYTHONPATH'}
            proc=subprocess.Popen([str(EDITOR),str(PROJECT),level,'-FlowAnimOpen='+asset,
                                   '-NoSplash','-NoLiveCoding','-nop4','-NoPythonPipInstall'],
                                  cwd=PROJECT.parent,env=env)
            return {'ok':True,'pid':proc.pid}
        except (OSError,ValueError,KeyError) as exc:
            return {'error':str(exc)}
    window.expose(open_flow_take)

    def open_flow_blender(key):
        url=urlsplit(window.get_current_url() or '')
        if (backend.closed.is_set() or (url.scheme,url.netloc)!=('http',f'127.0.0.1:{port}')
                or not isinstance(key,str) or not re.fullmatch('[0-9a-f]{32}',key)):
            return None
        home=LAB/'Results/UI03'
        try:
            job=home/key
            record=json.loads((job/'task.json').read_text(encoding='utf-8'))
            blend=job/'Manny/Blender/Manny.blend'
            if (record.get('id')!=key or record.get('route')!='MMR' or not blend.is_file()
                    or job.resolve().parent!=home.resolve() or not blend.resolve().is_relative_to(job.resolve())):
                return {'error':'未找到这个任务的 Blender 工程。'}
            exe=Path(os.environ['LOCALAPPDATA'])/'BlenderPortable/blender-4.5.17-windows-x64/blender.exe'
            env={k:v for k,v in os.environ.items() if not k.startswith(('FLOWHMR_', 'FLOWLAB_')) and k!='PYTHONPATH'}
            env['BLENDER_USER_RESOURCES']=str(LAB/'BlenderUser')
            proc=subprocess.Popen([str(exe),'--disable-autoexec',str(blend)],env=env,cwd=blend.parent)
            return {'ok':True,'pid':proc.pid}
        except (OSError,ValueError,KeyError) as exc:
            return {'error':str(exc)}
    window.expose(open_flow_blender)
