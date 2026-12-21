"""Export game → verify → publish local offline clips. A single UE process at a time."""
from suite import *
from concurrent.futures import ThreadPoolExecutor
def finish_one(key):
 # Use CPU verification in a separate process while the next clip is being captured.
 step('suite','audit',key);step('suite','release',key)
def main(keys):
 parallel=[]
 with ThreadPoolExecutor(max_workers=1) as pool:
  for k in keys:
   print('START EXPORT',k,flush=True)
   try:
    show(k);parallel.append((k,pool.submit(finish_one,k)))
   except Exception as ex:print('EXPORT FAILED',k,repr(ex),flush=True)
  for k,t in parallel:
   try:t.result();print('DONE',k,flush=True)
   except Exception as ex:print('CHECK FAILED',k,repr(ex),flush=True)
if __name__=='__main__':main(sys.argv[1:])