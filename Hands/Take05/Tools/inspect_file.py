from pathlib import Path
import bpy,sys,json,numpy as np
D=Path(__file__).resolve().parents[1]/'Build'
loc=Path(sys.argv[-1]);bpy.ops.wm.open_mainfile(filepath=str(loc),load_ui=False)
s=bpy.context.scene
mesh=s.objects['Hands_and_note'];arm=s.objects['Armature']
assert len(arm.data.bones)==46 and s.frame_end==180 and s.camera.name=='Eyes'
assert len(s.timeline_markers)==10
assert any(x.packed_file for x in bpy.data.images if 'Pocket' in x.name)
assert s.objects.get('Registry') is not None
print('Packed',[(x.name,bool(x.packed_file)) for x in bpy.data.images if any(k in x.name for k in ('Pocket','Card','Liner'))])
P=np.load(D/(sys.argv[-2]+'-rig.npz'))['P'];bones=json.loads((D/'bones.json').read_text())
maximum=0
for i in range(180):
 s.frame_set(i+1)
 ob=arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
 xyz=np.array([ob.pose.bones[k].matrix.translation[:] for k in bones])
 maximum=max(maximum,float(np.linalg.norm(xyz-P[i],axis=1).max())*10)
print('Checked 180 frames. Max positional deviation from baked tracks, mm',maximum)
assert maximum<.02
print('BLEND OK')