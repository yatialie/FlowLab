import unreal as u
from pathlib import Path
D='/Game/Watch'; L=Path('C:/FlowLab/Hands/Take04')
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
init('Skin04',True)
link(scalar(.71,460),P.MP_OPACITY)
skin="""
float2 s=UV*6.667;
float crease=Vtx.g;
float grain=frac(sin(dot(floor(s*55.),float2(19.171,111.27)))*1773.);
float flake=frac(sin(dot(floor(s*14.),float2(16.192,11.8)))*2637.);
float wave=sin(s.x*2.1+s.y*1.3+sin(s.y*3.1)*.57)*cos(1.16*s.x-1.9*s.y);
float seamMask=max(0.,sin(s.y*38.+sin(7.6*s.x)+.41*sin(18.*s.x+.81*s.y)));
float fade=saturate(.42*Vtx.r+.17*Vtx.b+.36*crease);
float3 c=lerp(float3(.486,.235,.139),float3(.54,.145,.084),fade);
c+=float3(.022,.009,.006)*wave;
c*=1.+.13*(grain-.5)+.072*(flake-.5)-.102*pow(seamMask,9.)*crease;
float blood=sin(s.x*4.1+s.y*1.35+sin(s.y*2.51+.3*sin(s.x*2.31))+.46*cos(s.y+.76*s.x));
c=lerp(c,c*float3(.74,1.,1.12),.40*smoothstep(.89,1.,blood)*(1.-Vtx.r)*saturate(.71-abs(s.y-2.)*.12));
return c;
"""
nrm="""
float2 v=UV*6.667;
float2 g=floor(v*53.);
float2 r=frac(sin(float2(dot(g,float2(24.6,54.3)),dot(g,float2(-44.2,4.1))))*4193.21)-.5;
float f=cos(v.y*38.+sin(7.6*v.x)+.41*sin(18.*v.x+.81*v.y));
float2 j=float2(r.x*.112,r.y*.112+.056*Vtx.g*f);
return normalize(float3(j,1.));
"""
surface(skin,nrm,"return (.489-.047*Vtx.r+.050*Vtx.g).xxx;",.34)
print('SAVED SKIN')