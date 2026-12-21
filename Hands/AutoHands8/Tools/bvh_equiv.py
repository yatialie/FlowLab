from skincheck import *
def run_dll(path,mt,valid):
 handle=ct.CDLL(str(path))
 check=handle.check;check.argtypes=[ct.c_int]*4+[ct.c_void_p]*6;check.restype=None
 chunks=[];start=time.time()
 for i in range(0,len(mt),8):
  memory=np.zeros((len(mt[i:i+8]),120,17),'i')
  pose=mt[i:i+8];active=np.ascontiguousarray(valid[i:i+8],'i')
  check(len(pose),len(tris),len(V),3,*[x.ctypes.data for x in (V,weights,tris,pose,active,memory)])
  chunks.append(memory)
 return np.vstack(chunks),time.time()-start
p=Path(sys.argv[1]);d=dict(np.load(p/'motion.npz'));ids=np.unique(np.linspace(0,len(d['valid'])-1,320).astype(int))
test={k:d[k][ids] for k in ('P','Q','valid')};p,q,_,_=resolve(test);m=mtx(p,q)
before,t0=run_dll(L/'Build/skincheck.dll',m,test['valid'])
after,t1=run_dll(L/'Build/skincheck7.dll',m,test['valid'])
print('MATCH',len(ids),np.array_equal(before,after),t0,t1)
assert np.array_equal(before,after)
(L/'Check/geometryCache.json').write_text(json.dumps(dict(n=len(ids),batches=len(ids)//8,identical=True,original=t0,cached=t1),indent=1))