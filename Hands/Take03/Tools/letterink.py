import unreal as u
from pathlib import Path
D='/Game/Watch'; L=Path('C:/FlowLab/Hands/Take03/Note')
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary;M=u.MaterialEditingLibrary;P=u.MaterialProperty
def setp(o,**kw):
 for k,v in kw.items():o.set_editor_property(k,v)
 return o
def material(n,unlit=False):
 m=u.load_asset(D+'/'+n) if E.does_asset_exist(D+'/'+n) else A.create_asset(n,D,u.Material,u.MaterialFactoryNew())
 assert m
 M.delete_all_material_expressions(m)
 if unlit:setp(m,shading_model=u.MaterialShadingModel.MSM_UNLIT)
 return m
def node(cls,x,y,**kw):return setp(M.create_material_expression(mat,cls,x,y),**kw)
def scalar(v,y=0):return node(u.MaterialExpressionConstant,-310,y,r=float(v))
def vector(v,y=0):return node(u.MaterialExpressionConstant3Vector,-400,y,constant=u.LinearColor(*v,1))
def inp(o,pin,target,slot):assert M.connect_material_expressions(o,pin,target,slot),slot
def link(o,p,pin=''):assert M.connect_material_property(o,pin,p)
def custom(code,params):
 ex=node(u.MaterialExpressionCustom,-425,-100)
 ins=[setp(u.CustomInput(),input_name=key) for key in params]
 setp(ex,inputs=ins,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,code=code)
 for k,v in params.items():inp(v,'',ex,k)
 return ex
def save():
 M.recompile_material(mat)
 assert E.save_loaded_asset(mat,False)
 print('MTRL',mat.get_name())
def color(n,v,gloss=.4,metal=0.,lit=True):
 global mat
 mat=material(n,not lit)
 link(vector(v),P.MP_BASE_COLOR if lit else P.MP_EMISSIVE_COLOR)
 if lit:
  link(scalar(gloss,250),P.MP_ROUGHNESS);link(scalar(metal,380),P.MP_METALLIC)
 save()
import json

for label in ['Script','Pattern']:
 n='T_'+label
 if not E.does_asset_exist(D+'/'+n):
  task=setp(u.AssetImportTask(),automated=True,filename=str(L/'Build'/(n+'.png')),destination_path=D,destination_name=n,replace_existing=False,save=True)
  A.import_asset_tasks([task])
 tex=u.load_asset(D+'/'+n);assert tex
 setp(tex,srgb=True);E.save_loaded_asset(tex,False)
 mat=material('M_'+label)
 M.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
 src=node(u.MaterialExpressionTextureSample,-930,-230,texture=tex)
 link(src,P.MP_BASE_COLOR,'RGB')
 link(scalar(.79),P.MP_ROUGHNESS);link(scalar(.24),P.MP_SPECULAR)
 save()
color('M_Blotter',(.022,.063,.058),.68)
color('M_Wax',(.275,.025,.018),.32)
color('M_Pewter',(.39,.23,.067),.28,.73)
print('SHADERS OK')

