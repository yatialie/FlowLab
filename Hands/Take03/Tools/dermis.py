import unreal as u
from pathlib import Path
D='/Game/Watch'; L=Path('C:/FlowLab/Hands/Take03')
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
def gfx(n,base,rough,metal,detail=''):
 global mat
 mat=material('M_'+n)
 M.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
 if detail:
  source=node(u.MaterialExpressionTextureCoordinate,-1030,-155)
  mask=node(u.MaterialExpressionVertexColor,-1030,155)
  shader=custom("""
float3 p=float3(Pos.x*10.,(1.-Pos.y)*10.,Pos.x*3.+Pos.y*2.);
float3 base=Albedo.rgb;
float grain=frac(sin(dot(floor(p*33),float3(1.924,41.857,23.11)))*746.733);
float dust=frac(sin(dot(floor(p*11),float3(11.17,3.648,71.3)))*3514.);
float tone=sin(6.*p.x+2.*p.z)*cos(4*p.y+3*p.x);
float rib=sin(p.y*25.+.3*sin(8*p.z))*sin(26*p.x+10*p.z);
float cut=sin(44*p.z+28*(p.x+p.y))*sin(44*p.z-28*(p.x+p.y));
"""+detail,{'Pos':source,'Mask':mask,'Albedo':vector(base,-515)})
  link(shader,P.MP_BASE_COLOR)
 else:link(vector(base),P.MP_BASE_COLOR)
 if n=='Skin03':
  pore=custom("""
    float2 p=Pos.xy*10.;
    float2 g=frac(sin(float2(dot(floor(p*39.),float2(29.7,45.)),dot(floor(p*41.),float2(56.,11.))))*6437.)-.5;
    float k=.087*(1.-saturate(Mask.r))+.015;
    float2 wrinkle=float2(.51,.81)*sin(p.y*18.4+sin(p.x*7.1)+sin(p.x*21.)*.12)*.028*Mask.b;
    return normalize(float3(k*g+wrinkle,1.));
  """,{'Pos':source,'Mask':mask})
  link(pore,P.MP_NORMAL)
  roughnode=custom("""return (.431+.032*Mask.b-.21*smoothstep(.23,.85,Mask.r)).xxx;""",{'Mask':mask})
  chan=node(u.MaterialExpressionComponentMask,-200,499,r=True);inp(roughnode,'',chan,'');link(chan,P.MP_ROUGHNESS)
 else:link(scalar(rough,280),P.MP_ROUGHNESS)
 link(scalar(metal,375),P.MP_METALLIC)
 if n=='Skin03':link(scalar(.33,460),P.MP_SPECULAR)
 save()
skin="""
float3 x=lerp(base,float3(.56,.193,.102),Mask.g*.47+Mask.b*.43);
float veins=sin(p.x*1.67+p.z*.9+.8*sin(p.y*1.15+1.27*sin(p.x*.8))+.36*cos(1.61*p.x+2.2*p.y));
float patch=.026*sin(dot(p,float3(1.9,-.72,.3)))*sin(.58*p.x-p.y*3.49)+.012*cos(7.9*p.x+3.9*sin(2.*p.y));
x+=float3(.72,.48,.39)*patch;
float hairline=sin(p.x*21.-p.y*.69+sin(.92*p.y));
x*=1.-.04*smoothstep(.98,1.,hairline)*saturate(-p.y);

x*=1+.026*tone+.118*(grain-.5)+.086*(dust-.5);
x=lerp(x,x*float3(.76,1.08,1.11),.25*smoothstep(.836,.999,veins)*saturate((7.-p.y)*.33));
float ridge=.07*sin(p.y*66+p.z*19+cos(5*p.x));
x*=1+ridge*smoothstep(.46,1.,Mask.g);
float nail=smoothstep(.12,.93,Mask.r);
float capillary=pow(abs(sin(p.y*11.5+p.x*.8+sin(p.z*9.)*.16+.27*tone)),12.);
float wrinkle=pow(abs(sin(p.y*22.3-.32*p.z+p.x*3.61+sin(p.x*6.)*.48+tone*.10)),18.);
x*=1.-(.085*wrinkle+.06*capillary)*saturate(.07+Mask.b*1.45);
x=lerp(x,x*float3(1.015,.79,.74),.36*smoothstep(.22,.73,Mask.b));
x*=1.-.11*smoothstep(.70,.98,dust)*smoothstep(.37,.81,tone);

float cuticle=smoothstep(.07,.26,Mask.r)*(1.-smoothstep(.26,.57,Mask.r));x*=1.-.09*cuticle;return lerp(x,float3(.632,.359,.308)*(.946+.069*grain+.017*tone),nail);
"""
cloth='return base*(.74+.21*grain+.16*dust+.19*rib+.10*sin(p.y*33.+p.z*9.));'
metal='return base*(.93+.12*grain+.05*dust+.022*tone);'

gfx('Skin03',(.51,.257,.163),.469,0,skin)


