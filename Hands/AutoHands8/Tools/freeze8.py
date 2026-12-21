"""Time-stamp measurement and pose files before looking at the new non-VR source.
Research and reporting programs are not imported by the pose controller."""
from record import ROOT as R,sha
from pathlib import Path
from datetime import datetime,timezone
import json,sys
def files():
 mods='measurement8 stages camera lens epipolar observe detect efficient fusion guard rescue reconstruct skeleton joints flow continuity presence domain follow production appearance8 boundary8 bridge8 carry8 periphery reacquire8 splice8 bind8 calibrate8 engine8 sleeve solve volumes surface skincheck separate stabilize depth rigid clearance ordering release_contact contact8 polish8 articulation subcheck stream quality blender post'.split()
 assets=['Assets/'+f for f in 'anatomic8.npy nails.npz fine.npz surface.json template.npz Contour8.blend SK_Contour8.fbx'.split()]
 extra=['NightShift/Source/NightShift/WatchMode.cpp','NightShift/Content/Watch/L_Ego.umap','NightShift/Content/Watch/SK_Contour8.uasset','Models/sequence.npz','Models/trust.npz','Models/bind12239.npz','Build/skincheck7.dll','Build/clearance.dll','Player/Windows/NightShift/Binaries/Win64/NightShift.exe']
 return {k:sha(R/k)for k in ['Tools/'+m+'.py'for m in mods]+assets+extra}
def verify(create=False):
 f=R/'Check/locked8.json';item=files()
 if not f.exists():
  if not create:raise FileNotFoundError('not locked')
  for k in ('Arcade','Lab'):
   assert (R/'Full'/k/'Calibrated/delivery.npz').exists()
  f.write_text(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(),files=item,gameProfile='game',quality='full',manualPoseKeys=0,sourceSha256=json.loads((R/'Sources/Campaign-verified.json').read_text())['sha256'],design='A contiguous regular first-person campaign segment at source PTS. Choose from source images only. No title, timestamps, object ID or reference joints enter inference. Sample visible hand counts at 2.5 s then every five seconds before processing. Secondary hand-positional checks use independent output geometry, never original game skeletons.'),indent=2))
 expected=json.loads(f.read_text());assert expected['files']==item,[k for k,d in item.items()if expected['files'].get(k)!=d]
 print('LOCK OK',len(item),expected['time'],flush=True)
 return expected
if __name__=='__main__':verify('seal' in sys.argv)