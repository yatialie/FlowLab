from pathlib import Path
import unreal as u,json
L=Path(__file__).resolve().parents[1]
for kind in ['Rifle','Pistol']:
 p=u.load_asset(f'/Game/Weapons/{kind}/Meshes/SM_{kind}')
 print('WEAPON',kind,p.get_bounding_box(),p.get_bounds())
 s=u.load_asset(f'/Game/Weapons/{kind}/Meshes/SKM_{kind}')
 print('SKEL',kind,s.get_bounds())
 q=u.load_asset(f'/Game/Characters/Mannequins/Anims/{kind}/MM_{kind}_Reload')
 print('ANIMATION',kind,q.get_play_length(),q.get_editor_property('additive_anim_type'))
 print('NOTIFY_CALLS',[n for n in dir(q) if 'notif' in n])
sk=u.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
x=u.AssetExportTask();x.object=sk;x.filename=str(L/'QA/Extrinsics.fbx');x.automated=True;x.prompt=False;x.replace_identical=True
opt=u.FbxExportOption();opt.set_editor_property('level_of_detail',False);opt.set_editor_property('collision',False);x.options=opt
print('NUMERIC REST FIT',u.Exporter.run_asset_export_task(x))
