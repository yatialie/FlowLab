import unreal as u
from pathlib import Path
D='/Game/Watch'; L=Path('C:/FlowLab/Hands/Take05')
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

def rgb(code):
 return custom(code,{'UV':uv,'Vtx':vc})
def fromred(z,y=0):
 return inpR(z,node(u.MaterialExpressionComponentMask,-256,y,r=True))
def inpR(z,r):
 inp(z,'',r,'');return r
def init(name,skin=False):
 global mat,uv,vc
 mat=material('M_'+name);M.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
 if skin:setp(mat,shading_model=u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
 uv=node(u.MaterialExpressionTextureCoordinate,-1180,-150)
 vc=node(u.MaterialExpressionVertexColor,-1180,165)
def surface(code,norm,rough,spec=.34):
 link(rgb(code),P.MP_BASE_COLOR)
 link(rgb(norm),P.MP_NORMAL)
 if isinstance(rough,float):link(scalar(rough,174),P.MP_ROUGHNESS)
 else:link(fromred(rgb(rough),255),P.MP_ROUGHNESS)
 link(scalar(spec,380),P.MP_SPECULAR)
 save()

for label in ['Card','Liner','Pocket']:
 init(label)
 nm='T_'+label
 if not E.does_asset_exist(D+'/'+nm):
  task=setp(u.AssetImportTask(),automated=True,filename=str(L/'Build'/(nm+'.png')),destination_path=D,destination_name=nm,replace_existing=False,save=True)
  A.import_asset_tasks([task])
 tex=u.load_asset(D+'/'+nm)
 assert tex
 setp(tex,srgb=True);E.save_loaded_asset(tex,False)
 src=node(u.MaterialExpressionTextureSample,-884,-217,texture=tex)
 link(src,P.MP_BASE_COLOR,'RGB')
 link(rgb("""float2 pos0=floor(UV*1158.);float2 v=frac(sin(float2(dot(pos0,float2(18.,12.16)),dot(pos0,float2(8.32,35.3))))*7413.7)-.5;return normalize(float3(v*.087,1.));"""),P.MP_NORMAL)
 link(scalar(.77),P.MP_ROUGHNESS);link(scalar(.22),P.MP_SPECULAR)
 save()
init('Gusset')
setp(mat,two_sided=True)
link(vector((.455,.48,.39)),P.MP_BASE_COLOR);link(scalar(.75),P.MP_ROUGHNESS)
save()
print('PAPER LOOK COMPLETE')