"""Use the unmodified project FAH routine, replacing only the reverse seek with sequential reads.
The temporary spool is local to the job and removed at close."""
from dual import *
import tempfile
sys.path.insert(0,str(TOOLS))
import detect
def exact(v,n,rev):
 assert rev
 with tempfile.TemporaryFile(dir=J) as buf:
  for i in range(n):
   good,img=v.read()
   if not good:raise ValueError(f'input stopped at {i}')
   buf.write(memoryview(img))
  if v.read()[0]:raise ValueError('extra decoded frame')
  for i in range(n-1,-1,-1):
   buf.seek(i*img.nbytes)
   yield np.frombuffer(buf.read(img.nbytes),dtype='u1').reshape(img.shape).copy()
detect.frames=exact
detect.take(sys.argv[1],sys.argv[2],tag='return',model='fah',fov=float(sys.argv[3]),edge=1920,enhance=True,reverse=True,flip=True)

