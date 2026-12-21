import unreal as u
m=u.load_asset('/MetaHumanCharacter/Body/IdentityTemplate/SKM_Body')
print('META',m,m.get_bounds(),m.get_editor_property('materials'))
task=u.AssetExportTask()
task.object=m
task.filename='C:/FlowLab/Hands/Source/Hands.fbx'
task.automated=True;task.prompt=False;task.replace_identical=True
op=u.FbxExportOption()
op.set_editor_property('level_of_detail',False)
op.set_editor_property('collision',False)

task.options=op
task.exporter=u.SkeletalMeshExporterFBX()
print('EXPORTED',u.Exporter.run_asset_export_task(task))
