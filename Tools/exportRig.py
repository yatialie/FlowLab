import unreal as u
m=u.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
assert m
t=u.AssetExportTask()
t.object=m
t.filename='C:/FlowLab/Rig/Manny.fbx'
t.automated=True
t.prompt=False
t.replace_identical=True
t.options=u.FbxExportOption()
t.options.set_editor_property("level_of_detail",False)
t.options.set_editor_property("collision",False)
assert u.Exporter.run_asset_export_task(t)
print('EXPORTED RIG',t.filename)
