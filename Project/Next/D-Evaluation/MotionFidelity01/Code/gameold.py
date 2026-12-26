"""Use the exact same game executable, viewpoints, clocks and sampling as Game01 R01."""
from library import *
old=ROOT/'Reference/Game01Old'
g=ROOT.with_name('Game01')
cases=[c for c in read(g/'Library/library.json')['cases'] if c['view']=='body']
assert len(cases)==16
assert sha(STAGE/'Binaries/Win64/UnrealEditor-FlowBridge.dll')==read(g/'Library/library.json')['dll']
def bake():
    import time
    log=old/f'bake-{int(time.time())}.log'
    ue(log,['-run=pythonscript','-script='+str(ROOT/'Code/ue_old.py'),'-nullrhi'],{**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},True)
    assert 'MF01_BAKE_OK' in log.read_text(encoding='utf-8-sig')
def play():
    rows=[]; proof={};dest=old/'Play'
    for c in cases:
        k=c['id'];d=old/k;info=read(d/'editor.json');m=read(d/'result.json')
        assert info['track']==sha(d/'Manny.json') and m['inputHash']==c['proof']['rgb']
        xyz=np.array(info['cm'])[:,0,:2]
        # Same static centring formula used by Game01/Code/retarget.py. No pose or trajectory fitting.
        xy=-(xyz.min(axis=0)+xyz.max(axis=0))*.5
        rows.append([dest/k,info['asset'],c['frames'],'candidate','body',0,*xy.tolist(),c['distance'],c['height']])
        proof[k]=dict(offset=xy.tolist(),assetHash=sha(STAGE/'Content'/(info['asset'][6:]+'.uasset')),editor=sha(d/'editor.json'),recognition=sha(d/'result.json'))
    render(dest,rows)
    for c in cases:
        k=c['id'];info=read(old/k/'editor.json')
        ex=np.array(info['cm']);ex[:,:,:2]+=proof[k]['offset']
        with np.load(dest/k/'motion.npz',allow_pickle=False) as f:
            motion=f['pose'][:,[f['bones'].tolist().index(b) for b in info['keys']],:3]
        error=np.linalg.norm(motion-ex,axis=2)*10
        proof[k].update(capture=read(dest/k/'proof.json'),checked=error.size,maxTransferMm=float(error.max()),commonSevenMm=float(error[:,:7].max()))
        print('UE readback',k,error.max(),flush=True)
    save(dest/'readback.json',proof)
    assert max(p['maxTransferMm'] for p in proof.values())<5
if __name__=='__main__':
    if sys.argv[1]=='bake':bake()
    elif sys.argv[1]=='play':play()
    else:raise ValueError('bake | play')
