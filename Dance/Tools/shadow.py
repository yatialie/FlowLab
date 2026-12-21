import unreal as u
D='/Game/Afterglow/'
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary;M=u.MaterialEditingLibrary;P=u.MaterialProperty
for name,val in [('M_Contact',.66),('M_Pool',.29)]:
 mat=u.load_asset(D+name) if E.does_asset_exist(D+name) else A.create_asset(name,D[:-1],u.Material,u.MaterialFactoryNew())
 M.delete_all_material_expressions(mat)
 mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
 mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
 mat.set_editor_property('two_sided',True)
 uv=M.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,-650,50)
 falloff=M.create_material_expression(mat,u.MaterialExpressionCustom,-330,50)
 k=u.CustomInput();k.set_editor_property('input_name','Coord');falloff.set_editor_property('inputs',[k])
 falloff.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
 falloff.set_editor_property('code',f'float2 v=Coord-.5;return {val}*exp(-dot(v,v)*20.);')
 assert M.connect_material_expressions(uv,'',falloff,'Coord')
 assert M.connect_material_property(falloff,'',P.MP_OPACITY)
 color=M.create_material_expression(mat,u.MaterialExpressionConstant3Vector,-300,-180)
 color.set_editor_property('constant',u.LinearColor(.003,.001,.01,1))
 assert M.connect_material_property(color,'',P.MP_EMISSIVE_COLOR)
 assert E.save_loaded_asset(mat,False)
 print('MTRL',name)

