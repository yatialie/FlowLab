from pathlib import Path
import sys,numpy as np
root=Path("C:/FlowLab/FlowHMR")
sys.path.insert(0,str(root))
from flowhmr.model_files import smplh_reference_path,smplh_available
from flowhmr.core.bodymodels.smplh_data import load_smplh_data
for ref in ('male','female','neutral'):
 if not smplh_available(ref):continue
 data=load_smplh_data(smplh_reference_path(ref))
 j=data['J_regressor']@data['v_template']
 j=j[:,[0,2,1]]*np.array([1,-1,1])
 print(ref, 'finger axes offsets from wrist',np.round((j[22:37]-j[20])*1000).astype(int).tolist())
 np.save(Path(__file__).parent/(ref+'-reference.npy'),j-j[0])

