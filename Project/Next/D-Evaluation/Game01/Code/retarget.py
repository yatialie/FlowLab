"""Bake through the shipping UI03/02 code without writing to its project or result tree."""
from library import *
import time
sys.path.insert(0,str(LAB/'Tools/Desktop/UI03'))
from conversion import blender,check_transfer,ENV
from stream import pack
def case_list():
    return read(ROOT/'Library/library.json')['cases']
def valid_job(job,c):
    m=read(job/'recognition.json')
    assert m['case']==c['id'] and m['library']==sha(ROOT/'Library/library.json')
    assert m['inputHash']==sha(job/'input.mp4')==c['proof']['rgb']
    if 'error' not in m:
        assert sha(job/m['motion'])==m['motionHash']
        if m['mode']=='body':assert sha((job/m['motion']).with_suffix('.fbx'))==m['fbxHash']
        else:assert sha((job/m['motion']).parent/'RigTargets.npz')==m['rigHash']
    return m
def convert(run,c,wait=False):
    job=run/c['id']
    if wait:
        start=time.time()
        while not (job/'recognition.json').exists():
            if time.time()-start>600:raise TimeoutError(str(job))
            time.sleep(3)
    m=valid_job(job,c)
    if 'error' in m:return
    out=job/'Manny'
    motion=job/m['motion']
    key=run.name+'_'+c['id']
    assert len(key)<=12
    if (out/'take.json').exists():
        spec=read(out/'take.json')
        if m['mode']=='body':
            assert spec['sourceMotion']==sha(motion) and spec['blenderFBX']==sha(out/'Blender/Manny.fbx')
        else:
            assert spec['inputMotion']==sha(motion.parent/'Performance.ahp') and spec['stream']==sha(out/'input.flm')
    else:
        spec=blender(out,motion,key) if m['mode']=='body' else pack(out,motion.parent,'hands',key)
    assert spec['fps']==30 and spec['frames']==m['frames']
    print(c['id'],m['offset'],spec['frames'],c['frames'],spec['name'],flush=True)
    return out
def import_cases(run,cases):
    folders=[convert(run,c) for c in cases]
    new=[str(out) for out in folders if out and not (out/'bake.json').exists()]
    if new:
        name='bake-'+cases[0]['id']+'-'+str(int(time.time()))
        path=run/(name+'.json')
        save(path,new)
        ue(run/(name+'.log'),['-run=pythonscript','-script='+str(ROOT/'Code/ue_many.py'),'-nullrhi'],{**ENV,'G01_BAKES':str(path)},True)
    for c,out in zip(cases,folders):
        if not out:continue
        m=read(out/'bake.json')
        s=read(out/'take.json')
        assert m['frames']==s['frames'] and m['asset']==s['base']+'/A_'+s['name']
        if s['mode']=='body':check_transfer(out,m)
        m['assetHash']=sha(STAGE/'Content'/(m['asset'][6:]+'.uasset'))
        m['mapHash']=sha(STAGE/'Content'/(m['level'][6:]+'.umap'))
        if (out/'proof.json').exists():assert read(out/'proof.json')==m
        else:save(out/'proof.json',m)
def replay(run,cases,name):
    dest=run/name;rows=[];proof={}
    for c in cases:
        job=run/c['id']
        m=valid_job(job,c)
        if 'error' in m:continue
        out=job/'Manny'
        info=read(out/'proof.json')
        assert info['assetHash']==sha(STAGE/'Content'/(info['asset'][6:]+'.uasset'))
        body=m['mode']=='body'
        # A single static framing offset, no body pose, heading or trajectory fitting.
        xy=np.zeros(2)
        if body:
            q=read(out/'poses.json')
            pelvis=np.array(q['frames'])[:,q['keys'].index('pelvis'),:2]
            xy=-(pelvis.min(axis=0)+pelvis.max(axis=0))*.5
        rows.append([dest/c['id'],info['asset'],m['frames'],'candidate',c['view'],0 if body else 180,*xy.tolist(),c['distance'],c['height']])
        proof[c['id']]=dict(assetHash=info['assetHash'],offset=xy.tolist(),recognition=sha(job/'recognition.json'))
    render(dest,rows)
    for d,*_ in rows:
        p=proof[d.name]
        p['capture']=read(d/'proof.json')
        with np.load(d/'motion.npz',allow_pickle=False) as f:
            keys=['pelvis','hand_l','hand_r','index_03_l','index_03_r','foot_l','foot_r']
            xyz=f['pose'][:,[f['bones'].tolist().index(k) for k in keys],:3]
        out=run/d.name/'Manny'
        expected=np.loadtxt(out/'editor.csv',delimiter=',')[:,1:].reshape(len(xyz),7,7)[:,:,:3]
        keep=np.ones(xyz.shape[:2],bool)
        if d.name[0]=='H':
            expected[:,:,:2]*=-1
            status=np.fromfile(out/'input.flm',dtype='<f4',offset=20).reshape(len(xyz),2,68)[:,:,0]
            keep[:,1:3]=keep[:,3:5]=status>0
            keep[:,5:]=False
        else:expected[:,:,:2]+=p['offset']
        delta=np.linalg.norm(xyz-expected,axis=-1)[keep]*10
        p.update(checked=int(keep.sum()),maxTransferMm=float(delta.max()))
        print('READBACK',d.name,p['maxTransferMm'],flush=True)
    save(dest/'readback.json',proof)
    assert all(p['maxTransferMm']<5 for p in proof.values()),'UE playback mismatch'
if __name__=='__main__':
    name,mode=sys.argv[1:3]
    assert re.fullmatch('[A-Za-z0-9_-]{1,8}',name)
    cases=[c for c in case_list() if not sys.argv[3:] or c['id'] in sys.argv[3:] or c['id'][0] in sys.argv[3:]]
    assert cases
    run=ROOT/'Runs'/name
    if mode in ('prepare','watch'):
        for c in cases:convert(run,c,mode=='watch')
    elif mode=='import':import_cases(run,cases)
    elif mode.startswith('Play') and re.fullmatch('Play[A-Za-z0-9]*',mode):replay(run,cases,mode)
    else:raise ValueError(mode)

