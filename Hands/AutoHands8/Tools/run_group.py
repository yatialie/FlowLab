"""Sequential detector runs. Files are kept so no input needs to be sent elsewhere."""
from observe import *
from rescue import ingest
from seal2 import seal
import concurrent.futures as cf
def post(key,src,where):
 step('reconstruct',where)
 step('continuity',src,where)
 print('PREDICTED',key,flush=True)
def go(keys):
 seal()
 todo=[];errors=[]
 with cf.ThreadPoolExecutor(1) as pool:
  for key in keys:
   d=R/'Runs'/key
   src=R/'Data'/(key+'.mp4')
   if not src.exists():src=R/'Bench/unseen'/(key+'.mp4')
   print('START SET',key,time.ctime(),flush=True)
   try:
    estimate(src,d)
    enhanced=ingest(src,d)
    todo.append((key,pool.submit(post,key,src,enhanced)))
   except Exception as ex:
    print('OBSERVATION FAILURE',key,repr(ex),flush=True);errors.append(key)
  for key,f in todo:
   try:f.result()
   except Exception as ex:print('RESOLVE FAILURE',key,repr(ex));errors.append(key)
 seal()
 if errors:raise RuntimeError(str(errors))
if __name__=='__main__':go(sys.argv[1:])