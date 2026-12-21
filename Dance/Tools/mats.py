import unreal as u
from pathlib import Path
D='/Game/Afterglow'; L=Path('C:/FlowLab/Dance')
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
mat=material('M_Lyra')
M.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
source=node(u.MaterialExpressionTextureSample,-1020,-415,texture=u.load_asset(D+'/T_Aster'))
normal=node(u.MaterialExpressionTextureSample,-770,380,texture=u.load_asset(D+'/T_Aster_N'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
col=node(u.MaterialExpressionVertexColor,-1030,15)
shader=custom("""
float3 x=Base.rgb;
float f=smoothstep(.18,.84,Mask.r);
float3 skin=x*float3(1.025,1.005,1.015);
float3 red=float3(2.65,.095,.22)*x;
float3 result=lerp(skin,red,f);
return lerp(result,x*float3(.59,.63,.88),saturate(Mask.g));
""",{'Base':source,'Mask':col})
link(shader,P.MP_BASE_COLOR);link(normal,P.MP_NORMAL)
link(scalar(.49,145),P.MP_ROUGHNESS);link(scalar(.31,246),P.MP_SPECULAR)
save()
sk=u.load_asset(D+'/SK_Lyra')
sk.set_material(0,mat) if hasattr(sk,'set_material') else None
mats=sk.get_editor_property('materials');element=mats[0].copy();element.set_editor_property('material_interface',mat);mats[0]=element;sk.set_editor_property('materials',mats)
E.save_loaded_asset(sk,False)
for name,val in [('M_Rose',(6.5,.145,.39)),('M_Mango',(5.8,1.4,.32)),('M_Ice',(.19,2.15,4.3)),('M_Dusk',(.085,.033,.053)),('M_Bar',(1.25,.12,.39))]:color(name,val,lit=False)
color('M_Brushed',(.038,.024,.052),.32,.72)
color('M_Smoke',(.014,.012,.024),.38,.43)
back="""
float2 p=UV;
float2 c=p-float2(0,151);
float radius=length(c);
float pulse=.5+.5*cos((BeatTime-.139)*10.8800);
float side=smoothstep(-145.,145.,p.x);
float3 tint=lerp(float3(.115,.50,1.0),float3(1.,.126,.236),side);
float3 col=float3(.009,.004,.023)+tint*.04;
float rim=abs(radius-142.);
float h=clamp(c.y/150.*.5+.5,0.,1.);
float3 solar=lerp(float3(.96,.016,.125),float3(1.,.305,.057),smoothstep(.05,.98,h));
float core=1.-smoothstep(140.8,142.,radius);
float edge=1.-smoothstep(139.,142.,radius);
float slats=frac((p.y-12.)/9.);
float chop=smoothstep(0.,.12,slats)*(1.-smoothstep(.92,1.,slats));
chop=lerp(chop,1.,smoothstep(145.,207.,p.y));
float ripple=.85+.15*cos(radius*.06-BeatTime*1.7);
col+=core*solar*(.10+.68*pow(h,2)+.26*pow(radius/142.,3))*chop*ripple;
col+=solar*(.23+.08*pulse)*exp(-rim*.027);
col+=solar*2.5*(1.-smoothstep(.65,1.35,rim))*chop;
col+=tint*.19*exp(-abs(radius-162.)*.055);
col+=tint*(.6+.65*pulse)*(1.-smoothstep(.15,1.15,abs(radius-159.)));
col+=solar*.85*exp(-abs(p.y-14.)*.044)*exp(-abs(p.x)*.004);
float a=atan2(c.y,c.x);
float fan=pow(saturate(cos(a*28.+BeatTime*.4)),12.);
col+=tint*.067*fan*exp(-abs(radius-195.)*.009)*smoothstep(148.,195.,radius);
for(int j=0;j<2;++j){
 float2 coord=(p+float2(7.*cos(BeatTime*.5+j*2.),-BeatTime*(6.+6.*j)))/(14.+j*17.);
 float2 cell=floor(coord);
 float2 hs=frac(sin(float2(dot(cell,float2(37.23,5.1)),dot(cell,float2(17.42,86.53))))*5427.21);
 float len=length(frac(coord)-(.12+.76*hs));
 float glint=pow(hs.x,4.)*(.65+.35*cos(4.*BeatTime+hs.y*50.));
 col+=lerp(tint,float3(1.,.61,.31),hs.y)*glint*(1.-smoothstep(.012,.07,len))*3.4;
}
"""
mat=material('M_Eclipse',True)
wall='float2 UV=float2(Pos.x,Pos.z);\n'+back+'return col;'
link(custom(wall,{'Pos':node(u.MaterialExpressionWorldPosition,-1030,-310),'BeatTime':node(u.MaterialExpressionTime,-935,140)}),P.MP_EMISSIVE_COLOR);save()
mat=material('M_Mirror')
fcode="""
float3 view=Pos-Eye;
float t=max(0.,(362.-Pos.y)/max(view.y,.1));
float2 UV=float2(Pos.x+view.x*t,-view.z*t);
float2 nn=floor(Pos.xy*float2(.23,2.1));
float grain=frac(sin(dot(nn,float2(17.432,83.614)))*27311.7)-.5;
UV+=grain*float2(10.,5.);
"""+back+"""
float ax=abs(Pos.x);
float d=abs(length(Pos.xy)-129.);
float ring=1.-smoothstep(.25,.68,d);
float arc=1.-smoothstep(.05,.48,abs(length(Pos.xy)-134.));
float edgeLight=pow(saturate((ax-60.)/140.),2);
float v=saturate(.09+.23*edgeLight-.00021*abs(Pos.y));
float3 fx=col*(.18+grain*.125)*v*1.95;
fx+=lerp(float3(.04,.53,.82),float3(1.,.086,.14),side)*(ring*.64+arc*.21);
fx+=tint*.17*exp(-d*.17);
fx+=tint*exp(-abs(ax-183.)*.072)*(.24+.18*grain);
return fx;
"""
light=custom(fcode,{'Pos':node(u.MaterialExpressionWorldPosition,-1020,-310),'BeatTime':node(u.MaterialExpressionTime,-950,170),'Eye':node(u.MaterialExpressionCameraPositionWS,-950,360)})
link(light,P.MP_EMISSIVE_COLOR);link(vector((.056,.050,.075),155),P.MP_BASE_COLOR);link(scalar(.22,320),P.MP_ROUGHNESS);link(scalar(.52,420),P.MP_METALLIC)
save()
print('FINAL MATERIALS')
exec((L/'Tools/night.py').read_text(encoding='utf-8'))

