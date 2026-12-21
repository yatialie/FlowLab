import unreal as u
from pathlib import Path
D='/Game/Watch'; L=Path(__file__).resolve().parents[1]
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
link(scalar(.49,460),P.MP_OPACITY)
rcoords=node(u.MaterialExpressionTextureCoordinate,-1160,450,coordinate_index=1)
joint=node(u.MaterialExpressionTextureCoordinate,-1160,695,coordinate_index=2)
def rgb(code):
 return custom(code,{'UV':uv,'Vtx':vc,'RestUV':rcoords,'JointUV':joint})
basis="""
float2 s=UV*6.667;
float2 xy=(RestUV-float2(.5,.69))/float2(.048,-.041);
float2 fj=(JointUV-float2(.5,.5))/float2(.134,-.47);
float side=fj.y;
float H=fj.x+.038*sin(8.*xy.x+5.*xy.y)+.012*sin(19.*xy.x-3.85*xy.y);
float d=exp(-H*H*7.)*smoothstep(.14,.58,abs(side));
float s1=sin(H*45.+.74*sin(6.5*xy.x)+.63*sin(5.*xy.y));
float s2=sin(H*29.+.52*sin(7.34*xy.y)-.56*cos(12.*xy.x)+1.95);
float fold=(pow(saturate(s1),4.)+.72*pow(saturate(s2),7.))*d;
float lightvein=sin(xy.x*3.64+.53*xy.y+1.17*sin(.96*xy.y+sin(xy.x))+.35*cos(1.61*xy.x-2.82*xy.y));
float vein=smoothstep(.882,1.,lightvein)*(1.-Vtx.r)*saturate(1.-abs(xy.y-2.96)*.24)*(1.-Vtx.b);
float broad=cos(xy.y*1.06+sin(1.98*xy.x))*sin(xy.x*1.72+cos(xy.y*.59));
float speck=cos(xy.x*7.83+sin(xy.y*5.63))*sin(xy.y*6.92+cos(xy.x*5.71));
float2 grid=floor(xy*38.);
float2 micro=frac(sin(float2(dot(grid,float2(8.14,6.13)),dot(grid,float2(71.431,11.056))))*921.38)-.5;
float2 low=floor(xy*20.);
float pore=frac(sin(dot(low,float2(95.17,19.07)))*5437.04);
float tend=pow(saturate(cos(3.32*(xy.x+.006*xy.x*xy.y-.21*sin(.74*xy.y)))),7.)*saturate(1.-abs(xy.y-4.6)*.39);
"""
skin=basis+"""
float warm=saturate(.31*Vtx.r+.56*Vtx.g+.15*Vtx.b+.21*d);
float3 base=lerp(float3(.445,.238,.162),float3(.484,.154,.112),warm);
base*=1.+.089*micro.x+.046*(pore-.5)+.035*speck+.049*broad+.075*tend;
base*=float3(1.,1.,1.)-vein*float3(.117,.024,-.064);
base*=1.-.155*fold;
base*=1.-.068*exp(-H*H*2.3)*abs(side);
base*=1.-.124*step(.998,pore)*saturate(.62+broad);
return base;
"""
nrm=basis+"""
float w=(cos(H*45.+.74*sin(6.5*xy.x)+.63*sin(5.*xy.y))*.102*pow(saturate(s1),2.)+cos(H*29.+.52*sin(7.34*xy.y)-.56*cos(12.*xy.x)+1.95)*.079*pow(saturate(s2),4.))*d;
float2 offset=micro*.077+float2(.049*vein-.042*tend,w);
return normalize(float3(offset,1.0));
"""
surface(skin,nrm,"return (.453-.034*Vtx.r+.08*Vtx.g).xxx;",.335)
def rgb(code):
 return custom(code,{'UV':uv,'Vtx':vc})
init('Nail04')
surface("""
float3 base=lerp(float3(.534,.249,.17),float3(.677,.391,.282),Vtx.g*.69);
base=lerp(base,float3(.71,.556,.378),Vtx.r*.72);
float stripe=cos(UV.x*95.+UV.y*.35);
return base*(1.+.021*stripe-.31*Vtx.b);
""","""return normalize(float3(.019*sin(UV.x*141.),.009*cos(UV.x*203.+UV.y),1.));""",.271,.345)
print('NEW LOOK')

mat=material('M_Measure')
pos=node(u.MaterialExpressionWorldPosition,-815,-155)
rgb=custom("""
float2 p=Pos.xz;
float2 st=p*.1;
float2 delta=max(fwidth(st),.0001);
float2 sdf=abs(frac(st+0.5)-0.5)/delta;
float gridStroke=1.-smoothstep(.16,.85,min(sdf.x,sdf.y));
float spot=1.-smoothstep(.48,1.60,length(sdf));
float2 major=abs(frac(st*.5+.5)-.5)*2.;
float crosshair=1.-smoothstep(.019,.028,min(major.x,major.y));
crosshair*=1.-smoothstep(.06,.11,max(major.x,major.y));
float r=exp(-.00013*dot(p*float2(.65,1.),p*float2(.65,1.)));
float3 shade=lerp(float3(.004,.006,.009),float3(.012,.021,.029),r);
float3 grid=float3(.009,.015,.019)*(gridStroke*.51+spot*1.18+crosshair*.66)*(.3+.7*r);
return shade+grid;
""",{'Pos':pos})
link(rgb,P.MP_EMISSIVE_COLOR)
link(vector((.026,.044,.057)),P.MP_BASE_COLOR)
link(scalar(.91,210),P.MP_ROUGHNESS);link(scalar(.032,360),P.MP_SPECULAR)
save()
