import time,os,sys
from pathlib import Path
root=Path('C:/FlowLab/FlowHMR');os.chdir(root)
sys.path.insert(0,str(root))
from flowhmr.runtime_environments import RUNTIME, WHEELS
if not RUNTIME.installed('cu121'):
 print('Awaiting verified CUDA 12.1 wheels')
 while not all((RUNTIME.downloads/'cu121'/w.relative).is_file() for w in WHEELS['cu121']):time.sleep(4)
 print('Installing')
 RUNTIME.install('cu121',lambda *a: None,lambda:None)
print(RUNTIME.select('cu121'))
RUNTIME.configure_process()
import torch,torchvision
print(torch.__version__,torchvision.__version__,torch.cuda.get_device_name(0))
print((torch.arange(7,device='cuda')**2).tolist())

