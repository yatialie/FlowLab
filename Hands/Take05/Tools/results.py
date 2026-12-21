from pathlib import Path
import numpy as np,csv,sys,json,shutil
from letter import *
O=Path(sys.argv[1]);T=O/'Checks';T.mkdir(exist_ok=True)
st=np.genfromtxt(L/'Review/runtime_Cedar-holds.csv',names=True,dtype=None,encoding='utf-8',delimiter=',')
rig=np.genfromtxt(L/'Review/Cedar-blender.csv',names=True,delimiter=',')
err=np.genfromtxt(L/'Review/Cedar-Player-bones.csv',names=True,delimiter=',')
names=np.genfromtxt(L/'Review/runtime_Cedar-touch.csv',names=True,dtype=None,encoding='utf-8',delimiter=',')
motion=dict(np.load(D/'runtime_Cedar.npz'));F=np.arange(180)
s={}
s['source_fps']=30;s['clip_range_inclusive']=[0,179];s['highlight_range_inclusive']=[75,164]
s['blender_count']=len(rig)
s['blender_conflicts']={k:int(np.sum(rig[k]>0))for k in rig.dtype.names[1:-1]}
s['ue_reconstructed_conflicts']=len((L/'Review/runtime_Cedar-issues.csv').read_text().splitlines())-1
s['ue_vs_export_max']={k:round(float(err[k].max()),5)for k in err.dtype.names[1:]}
s['contact_max']={k:round(float(st[k].max()),5)for k in st.dtype.names[6:]}
s['projection_px_median_p95_max']=np.round(np.percentile(motion['err'][:180],[50,95,100]),3).tolist()
proj=lambda t:t[...,:2]*[1,-1]*input0['foc']/(input0['dist']-t[...,2:])+input0['princip']
obs=np.load(D/'cal.npz');input0=obs
coords=[]
for i in range(180):
 back,pocket,card=models(motion,i)
 a=motion['bodyP'][i,1];q=motion['bodyQ'][i,1]
 edge=(card[np.arange(0,63,7)]-a)@q
 height=np.interp(W/2,edge[:,0],edge[:,1])-lip(W/2)
 sel=names[names['frame']==i];g1=sel[sel['object']!='card']['mm'].min();g2=sel[sel['object']=='card']['mm'].min()
 z=10*min(np.min(back[:,2]),np.min(pocket[:,2]));coords.append([i,z,g1,g2,height*10,*np.round(proj(back[0]),3),*np.round(proj(card[6]),3)])
xy=np.asarray(coords)
s['envelope_off_desk_2mm']=int(np.flatnonzero(xy[:,1]>2.)[0])
s['off_desk_no_fingertip_within_2mm']=int(np.sum((xy[:,1]>2.)&(xy[:,2]>2.)))
s['insert_bottom_at_opening_center']=int(np.flatnonzero(xy[:,4]>0.)[0])
s['withdrawn_without_grip_after_frame_120']=int(np.sum(xy[120:,3]>2))
print(json.dumps(s,indent=2))
assert len(st)==10 and len(rig)==721 and len(err)==180
assert not any(s['blender_conflicts'].values()) and s['ue_reconstructed_conflicts']==0
assert s['contact_max']['gap_p95_mm']<=1. and s['contact_max']['marker_drift_mm']<=2. and s['contact_max']['centroid_drift_mm']<=2.
assert s['off_desk_no_fingertip_within_2mm']==0
np.savetxt(T/'Events.csv',xy,header='frame,lowest_envelope_mm,envelope_nearest_finger_mm,card_nearest_finger_mm,exposed_center_mm,projected_lower_left_x,lower_left_y,projected_card_corner_x,card_corner_y',delimiter=',',fmt='%.5f',comments='')
(T/'Checks.json').write_text(json.dumps(s,indent=2),encoding='utf8')
items={'Source-frames.csv':'Build/timing.csv','FAH-hands.jsonl':'Source/FAH-raw.jsonl','Grips.csv':'Review/runtime_Cedar-holds.csv','Blender-contacts.csv':'Review/Cedar-blender.csv','UE-bones.csv':'NightShift/Saved/Proof/Player/Bones.csv','UE-bone-delta.csv':'Review/Cedar-Player-bones.csv','UE-finger-nearest.csv':'Review/runtime_Cedar-touch.csv','UE-issues.csv':'Review/runtime_Cedar-issues.csv','UE-recheck.txt':'Logs/cedarMesh.log','Blender-recheck.txt':'Logs/rigCedar.log','Blender-open.txt':'Logs/InspectCedar.log','Source.txt':'Source/6787193.txt'}
for dst,src in items.items():shutil.copy2(L/src,T/dst)
for n,out in [('CedarTrial','Input-test.txt'),('Cedar4K','Game-log.txt'),('CedarLow','Low-log.txt')]:
 rows=(L/'Logs'/(n+'.log')).read_text(encoding='utf8',errors='replace').splitlines()
 lines=[r for r in rows if any(t in r for t in ['LogTemp: Display: PROOF ','WATCH:','LogLoad: LoadMap: /Game/Watch/L_Letter','LogExit: Exiting.','LogWorld: Bringing World /Game/Watch/L_Letter'])]
 assert any('WATCH: ready' in r for r in lines)
 if n=='CedarTrial':assert sum('WATCH: stopped' in r for r in lines)==5
 else:assert any('PROOF 179' in r for r in lines)
 (T/out).write_text('\n'.join(lines),encoding='utf8')
print('Summaries OK')
