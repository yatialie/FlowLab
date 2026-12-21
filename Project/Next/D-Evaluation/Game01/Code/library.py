"""Record Game01 via a private UE 5.9 game process. All frame ids start at 0."""
from pathlib import Path
import json,sys,os,hashlib,subprocess as sp,math,re
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
LAB=ROOT.parents[3]
STAGE=ROOT/'Stage'
ENGINE=Path('C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64')
PY=LAB/'FlowHMR/runtime/python.exe'
BONES=['head','upperarm_l','upperarm_r','lowerarm_l','lowerarm_r','hand_l','hand_r','thigh_l','thigh_r','calf_l','calf_r','foot_l','foot_r','ball_l','ball_r']
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    p.parent.mkdir(exist_ok=True,parents=True)
    t=p.with_suffix('.writing')
    t.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
    t.replace(p)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cmd(a,**kw):
    sp.run(list(map(str,a)),creationflags=sp.CREATE_NO_WINDOW,check=True,stdin=sp.DEVNULL,**kw)
def ff(*a):cmd(['ffmpeg','-nostdin','-v','error','-hide_banner','-y',*a])
def ue(log,flags,env=None,editor=False):
    binary='UnrealEditor-Cmd.exe' if editor else 'UnrealEditor.exe'
    with log.with_suffix('.console').open('wb') as f:
        cmd([ENGINE/binary,STAGE/'FlowBridge.uproject',*flags,'-unattended','-nosound','-NoLiveCoding','-NoPythonPipInstall','-NoSaveConfig','-NoErrorReport','-NoSplash','-NoScreenMessages','-nop4','-ModelContextProtocolPort=8964','-abslog='+str(log)],stdout=f,stderr=sp.STDOUT,cwd=STAGE,env=env,timeout=1000)
    errors=[s for s in log.read_text(encoding='utf-8-sig',errors='ignore').splitlines() if ': Error:' in s]
    if errors:raise ValueError(errors[:5])
def catalog():
    assets=read(ROOT/'Audit/assets.json')
    actions=[
     ('待机呼吸','待机','MM_Idle',0,445),
     ('向前行走','移动','MF_Unarmed_Walk_Fwd',-68,735),
     ('后退','移动','MF_Unarmed_Walk_Bwd',75,920),
     ('向左横移','移动','MF_Unarmed_Walk_Left',0,655),
     ('向前跑','移动','MF_Unarmed_Jog_Fwd',-80,1440),
     ('向右跑','移动','MF_Unarmed_Jog_Right',0,1370),
     ('快速冲刺','移动','MM_Dash',76,1250),
     ('起跳','腾空','MM_Jump',-32,490),
     ('空中下落姿势','腾空','MM_Fall_Loop',28,445),
     ('落地缓冲','腾空','MM_Land',-32,445),
     ('近战第一击','近战','MM_Attack_01',-54,505),
     ('近战第二击','近战','MM_Attack_02',32,485),
     ('近战第三击','近战','MM_Attack_03',-65,540),
     ('蓄力攻击','近战','MM_ChargedAttack',48,550),
     ('正面受击失衡','受击','MM_Death_Front_01',-40,575),
     ('左侧受击失衡','受击','MM_Death_Left_01',-12,505),
     ('步枪换弹','第一人称','MM_Rifle_Reload',180,0),
     ('手枪换弹','第一人称','MM_Pistol_Reload',180,0),
     ('装备步枪','第一人称','MM_Rifle_Equip',180,0),
     ('装备手枪','第一人称','MM_Pistol_Equip',180,0)]
    out=[]
    for i,(title,group,asset,yaw,distance) in enumerate(actions):
        hand=not distance
        a=assets[asset]
        assert 'AAT_NONE' in a['type']
        path=a['path']
        src=STAGE/'Content'/(path.removeprefix('/Game/')+'.uasset')
        view=asset.split('_')[1] if hand else 'body'
        n=round(a['seconds']*30)
        if asset=='MM_Idle': n=min(n,75)
        angle=np.deg2rad(yaw)
        x,y=np.array([s['pelvis'][:2] for s in a['samples']]).T
        X=x*np.cos(angle)-y*np.sin(angle);Y=x*np.sin(angle)+y*np.cos(angle)
        ox,oy=(0,0) if hand else (round(-(X.min()+X.max())/2,3),round(-(Y.min()+Y.max())/2,3))
        out.append(dict(id='H%02d'%(i-15) if hand else 'B%02d'%(i+1),title=title,group=group,asset=path,assetHash=sha(src),
            view=view,fps=30,frames=n,sourceDuration=a['seconds'],yaw=yaw,x=ox,y=oy,distance=distance,height=100 if distance else 0))
    return out
def render(base,rows):
    base.mkdir(exist_ok=False,parents=True)
    deck=base/'deck.txt'
    deck.write_text(''.join('|'.join(map(str,row))+'\n' for row in rows),encoding='ascii')
    ue(base/'capture.log',['-game','-Deck='+str(deck),'-BENCHMARK','-FPS=30','-BENCHMARKSECONDS=2400','-RenderOffscreen','-ForceRes','-ResX=1920','-ResY=1080','-windowed','-NoTextureStreaming'])
    for dest,path,n,*extra in rows:
        if len(list(dest.glob('*.jpg')))!=n:raise RuntimeError(f'{dest} frame count')
        with (dest/'poses.csv').open() as f:
            bones=f.readline().strip().split(',')[8:]
            raw=np.loadtxt(f,delimiter=',')
        assert raw.shape==(n,8+len(bones)*7) and np.isfinite(raw).all()
        assert np.array_equal(raw[:,0],np.arange(n))
        poses=raw[:,8:].reshape(n,len(bones),7)
        assert np.allclose(np.linalg.norm(poses[:,:,3:],axis=-1),1,atol=.002)
        assert np.ptp(raw[:,1:8],axis=0).max()<.001
        print(dest.name,n,len(bones),raw[0,1:8],np.ptp(poses[:,bones.index('pelvis'),:3],axis=0).round(1),flush=True)
        np.savez_compressed(dest/'motion.npz',bones=bones,frames=raw[:,0].astype('i'),view=raw[:,1:8],pose=poses)
        ff('-framerate',30,'-i',dest/'%06d.jpg','-an','-frames:v',n,'-vf','setsar=1','-pix_fmt','yuv420p','-vcodec','libx264','-threads',6,'-preset','veryfast','-crf','12','-g',15,'-movflags','+faststart',dest/'rgb.mp4')
        save(dest/'proof.json',dict(asset=path,n=n,camera=raw[0,1:8].tolist(),rgb=sha(dest/'rgb.mp4'),poses=sha(dest/'motion.npz'),raw=sha(dest/'poses.csv')))
def shoot(base):
    cases=catalog()
    rows=[[base/c['id'],c['asset'],c['frames'],'source',c['view'],c['yaw'],c['x'],c['y'],c['distance'],c['height']] for c in cases]
    render(base,rows)
    for c in cases:c['proof']=read(base/c['id']/'proof.json')
    save(base/'library.json',dict(cases=cases,dll=sha(STAGE/'Binaries/Win64/UnrealEditor-FlowBridge.dll'),format='Game01.1'))
if __name__=='__main__':shoot(ROOT/(sys.argv[1] if len(sys.argv)>1 else 'Library'))

