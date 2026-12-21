"""Geometry QA on the fixed rest mesh, including separate nail plates.
Test distinct digits with each other, palm, wrist, and between hands.
Explicitly exclude faces across the web and contact between the continuous palm and wrist.
"""
import ctypes as ct,time,sys
from stream import *
from surface import skin,nail,Wold
def tri(faces):
 return np.array([[x[0],x[j],x[j+1]] for x in faces for j in range(1,len(x)-1)],dtype=np.int32)
V=np.vstack([skin['V'],nail['V']]).astype('f')
weights=np.vstack([skin['W'],nail['W']]).astype('f')
F=np.vstack([tri(json.loads((D/'surface.json').read_text())),tri(nail['faces'])+len(skin['V'])])
G=np.r_[Wold.argmax(1),nail['W'].argmax(1)]
part=np.where(G>=2,(G-2)//3,np.where(G==0,5,6)).astype('i')
fg=part[F]
labels=np.where(fg.min(1)==fg.max(1),fg[:,0],7)
tris=np.ascontiguousarray(np.c_[F,labels],dtype='i')
pairs0=np.array([(k,r,k,s)for k in range(2)for r in range(8) for s in range(r)]+[(0,x,1,y) for x in range(8) for y in range(8)],dtype='i')
def mtx(P,Q):
 # Convert from proper rotation on mirrored rest to actual vertices in canonical rest.
 f=np.repeat(xflips,len(A),0);H=Q*f[None,:,None]
 shift=P-(H@np.tile(A,(2,1))[...,None])[...,0]
 return np.ascontiguousarray(np.concatenate([H,shift[...,None]],-1),dtype='f')
_compiled=ct.CDLL(str(L/'Build/skincheck7.dll'))
def run(T,valid,threads=5):
 dll=_compiled
 call=dll.check;call.argtypes=[ct.c_int]*4+[ct.c_void_p]*6;call.restype=None
 out=np.zeros((len(T),120,17),'i');mask=np.ascontiguousarray(valid,'i')
 call(len(T),len(tris),len(V),threads,*[a.ctypes.data for a in [V,weights,tris,T,mask,out]])
 return out
def analyze(file,prefix='',raw=False,stride=1,threads=5):
 path=Path(file);m=dict(np.load(path));s=time.time()
 sub={k:m[k][::stride] for k in ['valid',*(['rawP','rawQ'] if raw else ['P','Q'])]}
 p,q,_,_=resolve(sub,raw);z=run(mtx(p,q),sub['valid'],threads)
 count=z[:,:,0];fr,idx=np.where(count>0)
 # Every entry is an actual surface triangle intersection. Publish both frame counts and distribution.
 hit=fr*stride;categories=np.where(idx>=56,2,np.where(pairs0[idx,1]>=5,1,0))
 names0=['digit_digit','digit_palm_or_wrist','between'];parts=[len(np.unique(hit[categories==j])) for j in range(3)]
 frames=int(np.sum(count.max(1)>0))
 res=dict(frames=len(z),checked=stride,hitFrames=frames,largePairsFrames=int(np.sum(count.max(1)>=20)),maxTriangles=int(count.max()),**dict(zip(names0,parts)))
 print(prefix,path.stem,'raw' if raw else 'solved',res,'seconds',round(time.time()-s,2),flush=True)
 top=sorted([(int((count[:,k]>0).sum()),int(k),list(pairs0[k]),int(count[:,k].max()))for k in np.unique(idx)],reverse=True)
 print('top (frames,pair index,hand,digit,hand,digit,peak)',top[:7],flush=True)
 stem=path.stem+('-raw' if raw else '')+'-skin'+prefix
 np.savez_compressed(path.parent/(stem+'.npz'),frame=hit,pair=idx,cross=z[fr,idx],stride=stride,frames=len(z))
 (path.parent/(stem+'.json')).write_text(json.dumps(res,indent=2))
 return z
if __name__=='__main__':
 for name in sys.argv[1:]:
  for raw in (True,False):analyze(name,raw=raw)
