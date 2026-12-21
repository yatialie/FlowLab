import unreal as u
from pathlib import Path
D='/Game/Watch'; L=Path('C:/FlowLab/Hands')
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
 link(scalar(rough,280),P.MP_ROUGHNESS);link(scalar(metal,375),P.MP_METALLIC)
 if n=='Skin':link(scalar(.33,460),P.MP_SPECULAR)
 save()
skin="""
float3 x=lerp(base,float3(.56,.193,.102),Mask.g*.54+Mask.b*.31);
float veins=sin(p.x*1.9+p.z*.85+1.27*sin(p.y*1.09+.83*sin(p.z*2)));
x*=1+.018*tone+.066*(grain-.5)+.042*(dust-.5);
x=lerp(x,x*float3(.76,1.08,1.11),.22*smoothstep(.935,.997,veins)*saturate(-p.y*.4));
float ridge=.07*sin(p.y*66+p.z*19+cos(5*p.x));
x*=1+ridge*smoothstep(.46,1.,Mask.g);
float nail=smoothstep(.33,.74,Mask.r);
return lerp(x,float3(.735,.415,.326)*(.97+.07*grain),nail);
"""
cloth='return base*(.74+.21*grain+.16*dust+.19*rib+.10*sin(p.y*33.+p.z*9.));'
metal='return base*(.93+.12*grain+.05*dust+.022*tone);'
for item in [('Skin',(.62,.327,.194),.508,0,skin),('Storm',(.032,.068,.077),.71,0,cloth),('Rib',(.033,.052,.057),.73,0,cloth),('Rubber',(.024,.027,.029),.51,.12,'return base*(.84+.2*grain+.18*dust+.4*cut);'),('Lacquer',(.078,.095,.103),.315,.55,metal),('Gunmetal',(.137,.162,.174),.283,.71,metal),('Copper',(.74,.274,.065),.326,.68,metal),('Ink',(.897,.797,.52),.48,.15),('Chrome',(.7,.75,.83),.194,.72),('Glass',(.076,.15,.168),.15,.62),('Led',(.84,.77,.53),.175,.35),('Switch',(.96,.08,.007),.34,.15,metal)]:gfx(*item)
sk=u.load_asset(D+'/SK_Field');mats=sk.get_editor_property('materials')
for i,slot in enumerate(mats):
 name=str(slot.get_editor_property('material_slot_name'))
 element=slot.copy();element.set_editor_property('material_interface',u.load_asset(D+'/M_'+name));mats[i]=element
sk.set_editor_property('materials',mats);E.save_loaded_asset(sk,False)
for name,base in [('Gold',(8.3,3.15,.6)),('Mint',(.11,2.7,1.32)),('Tungsten',(18.,7.8,2.06)),('Frost',(.15,.49,.81)),('Ruby',(4.55,.047,.012))]:color('M_'+name,base,lit=False)
for name,tone,rough,metal in [('Paper',(.58,.478,.319),.74,0),('Green',(.04,.113,.105),.59,.25),('Black',(.012,.016,.019),.45,.11),('Red',(.36,.042,.02),.42,.32),('Blue',(.027,.07,.097),.46,.29),('Ivory',(.68,.62,.48),.56,0)]:color('M_'+name,tone,rough,metal)
for name in ['Oak','Patina']:
 mat=material('M_'+name)
 for suffix,ty,kind in [('D',P.MP_BASE_COLOR,u.MaterialSamplerType.SAMPLERTYPE_COLOR),('N',P.MP_NORMAL,u.MaterialSamplerType.SAMPLERTYPE_NORMAL),('R',P.MP_ROUGHNESS,u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)]:
  tex=node(u.MaterialExpressionTextureSample,-665,{'D':-280,'N':15,'R':295}[suffix],texture=u.load_asset(D+'/T_'+name+'_'+suffix),sampler_type=kind)
  link(tex,ty,'R' if suffix=='R' else 'RGB')
 save()
print('SHADERS DONE')
