"""Runs only inside the UE 5.9 editor commandlet, with an isolated task directory."""
from pathlib import Path
import json
import os
import math
import traceback
import unreal as u

folder=Path(os.environ['FLOW_BAKE_DIR'])
spec=json.loads((folder/'take.json').read_text(encoding='utf-8'))
hands=spec['mode']=='hands'
mmr=spec.get('route')=='MMR' and not hands
name=spec['name']
base=spec['base']
anim_name='A_'+name
asset=base+'/'+anim_name
level=base+'/L_'+name
E=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()


def setp(o,**props):
    for k,v in props.items():
        o.set_editor_property(k,v)
    return o


def material(name,color):
    path='/Game/FlowLab/Studio/'+name
    if E.does_asset_exist(path):
        return u.load_asset(path)
    mat=tools.create_asset(name,'/Game/FlowLab/Studio',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    u.MaterialEditingLibrary.set_material_instance_parent(mat,u.load_asset('/Engine/BasicShapes/BasicShapeMaterial'))
    assert u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mat,'Color',u.LinearColor(*color,1.))
    assert E.save_loaded_asset(mat,False)
    return mat


def make_level(mesh,seq,bounds):
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    def spawn(cls,label,x,y,z,yaw=0,pitch=0):
        item=actors.spawn_actor_from_class(cls,u.Vector(x,y,z),u.Rotator(roll=0,pitch=pitch,yaw=yaw))
        item.set_actor_label(label)
        return item
    cube=u.load_asset('/Engine/BasicShapes/Cube')
    slate=material('MI_FlowSlate',(.056,.08,.12))
    navy=material('MI_FlowNavy',(.018,.036,.06))
    line=material('MI_FlowLine',(.10,.145,.19))
    teal=material('MI_FlowTeal',(.038,.44,.42))
    def box(label,pos,dims,mat):
        item=spawn(u.StaticMeshActor,label,*pos)
        c=item.static_mesh_component
        c.set_static_mesh(cube)
        c.set_material(0,mat)
        item.set_actor_scale3d(u.Vector(*[v*.01 for v in dims]))
    low,high=bounds
    mid=[(a+b)*.5 for a,b in zip(low,high)]
    cx,cy=(0.,0.) if hands else (mid[0],mid[1])
    radius=max(high[0]-low[0],high[1]-low[1],340.)
    facing=1 if hands else -1
    back=cy+facing*(radius*.6+140.)
    box('Ground',(cx,cy,-2),(radius+2800,radius+2100,4),slate)
    box('Backdrop',(cx,back,220),(radius+2800,6,1900),navy)
    for i in range(-12,13):
        box('Stage seam',(cx+i*70,back-facing*3.1,185),(.65,.4,1250),slate)
        box('Grid X',(cx,cy+i*50,.02),(1250,.65,.04),line)
        box('Grid Y',(cx+i*50,cy,.02),(.65,1250,.04),line)
    for i in range(-6,7):
        box('Seam',(cx,back-facing*3.1,160+i*70),(1700,.4,.65),slate)
    box('Inlay',(cx,back-facing*3.6,25),(1700,1,1.2),teal)
    actor=spawn(u.SkeletalMeshActor,anim_name,0,0,0)
    actor.set_editor_property('tags',['FlowActor'])
    c=actor.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    ad=setp(c.get_editor_property('animation_data'),anim_to_play=seq,saved_looping=True,saved_playing=True,saved_play_rate=1.)
    setp(c,animation_data=ad,visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    sun=spawn(u.DirectionalLight,'Key',cx-250,cy+500,500,-58,-48)
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_editor_property('intensity',3.5)
    for i,(x,y,z,yaw,pitch,power,color) in enumerate([
            (-290,160,360,-30,-32,24,(198,224,255)),
            (330,230,185,-145,-10,14,(252,217,183)),
            (30,-220,335,90,-33,26,(157,225,255))]):
        lamp=spawn(u.RectLight,'Fill '+str(i),cx+x,cy+y,z,yaw,pitch)
        lc=lamp.get_component_by_class(u.RectLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        setp(lc,source_width=300.,source_height=210.,attenuation_radius=1750.,intensity=float(power),
             light_color=u.Color(*color,255),cast_shadows=False)
    if hands:
        cam=spawn(u.CameraActor,'First person',0,12+float(spec.get('eyeDeltaCm',0.)),160,90)
        fov=float(spec['fov'])
    else:
        dist=max(420.,(high[0]-low[0]+130.)*1.25,(high[2]-low[2]+50.)*1.95)+(high[1]-low[1])*.5
        # Front of a neutral Manny faces +Y.
        cam=spawn(u.CameraActor,'Full body',cx,cy+dist,max(mid[2],85)+30,-90,-math.degrees(math.atan2(30,dist)))
        fov=52.
    setp(cam,tags=['FlowEyes'],auto_activate_for_player=u.AutoReceiveInput.PLAYER0)
    setp(cam.camera_component,field_of_view=fov,aspect_ratio=float(spec['aspect']),constrain_aspect_ratio=True)
    spawn(u.PlayerStart,'Start',0,-600,100)
    actors.select_nothing()
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert u.EditorLoadingAndSavingUtils.save_map(world,level)
    print('FLOWMAP',level)


def evaluate(seq):
    ext=u.AnimPoseExtensions
    opts=u.AnimPoseEvaluationOptions()
    keys=['pelvis','hand_l','hand_r','index_03_l','index_03_r','foot_l','foot_r']
    bounds=keys+['head','upperarm_l','upperarm_r','lowerarm_l','lowerarm_r','ball_l','ball_r']
    if mmr:bounds+=['calf_l','calf_r','thigh_l','thigh_r','middle_03_l','middle_03_r']
    extra=[]
    mins=[1.e8]*3
    maxs=[-1.e8]*3
    with (folder/'editor.csv').open('w',encoding='ascii') as file:
        for i in range(spec['frames']):
            pose=ext.get_anim_pose_at_frame(seq,i,opts)
            row=[i];points=[]
            for k in bounds:
                t=ext.get_bone_pose(pose,k,u.AnimPoseSpaces.WORLD)
                v=t.translation;q=t.rotation
                if mmr:points.append([v.x,v.y,v.z,q.x,q.y,q.z,q.w])
                for j,x in enumerate((v.x,v.y,v.z)):
                    assert math.isfinite(x)
                    mins[j]=min(mins[j],x)
                    maxs[j]=max(maxs[j],x)
                if k in keys:row.extend([v.x,v.y,v.z,q.x,q.y,q.z,q.w])
            if mmr:extra.append(points)
            file.write(','.join(map(str,row))+'\n')
    if mmr:
        (folder/'poses.json').write_text(json.dumps(dict(keys=bounds,frames=extra),separators=(',',':')),encoding='utf-8')
    return [mins,maxs]

def import_blender(skeleton):
    # This FBX is already on Manny. Import native animation tracks verbatim.
    src=folder/'Blender/Manny.fbx'
    assert src.is_file()
    opt=setp(u.FbxImportUI(),automated_import_should_detect_type=False,import_mesh=False,
             import_animations=True,import_materials=False,import_textures=False,import_as_skeletal=True,
             skeleton=skeleton,mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION)
    setp(opt.anim_sequence_import_data,import_bone_tracks=True,use_default_sample_rate=False,
         custom_sample_rate=30,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    task=setp(u.AssetImportTask(),automated=True,filename=str(src),destination_path=base,
              destination_name=anim_name,replace_existing=False,save=False,options=opt,factory=u.FbxFactory())
    tools.import_asset_tasks([task])
    seq,=[o for o in task.get_objects() if isinstance(o,u.AnimSequence)]
    assert seq.get_editor_property('skeleton')==skeleton
    assert seq.get_name()==anim_name,seq.get_path_name()
    lib=getattr(u,'AnimationLibrary',None) or u.AnimationBlueprintLibrary
    tracks=[str(t) for t in lib.get_animation_track_names(seq)]
    assert all(k in tracks for k in ('root','pelvis','hand_l','hand_r','foot_l','foot_r','ball_l','ball_r')),tracks
    count=lib.get_num_keys(seq)
    assert count==spec['frames'],(count,spec['frames'])
    print(f'FLOW_MMR_IMPORT keys={count} bones={len(tracks)}')
    return seq


def main():
    mesh=u.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
    skeleton=mesh.get_editor_property('skeleton')
    assert not E.does_asset_exist(asset), 'UE 目标已存在，拒绝覆盖'
    if mmr:
        seq=import_blender(skeleton)
        seq.set_preview_skeletal_mesh(mesh)
    else:
        factory=setp(u.AnimSequenceFactory(),target_skeleton=skeleton,preview_skeletal_mesh=mesh)
        seq=tools.create_asset(anim_name,base,u.AnimSequence,factory)
        assert seq is not None and u.FlowBakeLibrary.bake_capture(seq,mesh,str(folder/'input.flm'))
    assert abs(seq.get_play_length()-(spec['frames']-1)/spec['fps'])<.001,seq.get_play_length()
    assert E.save_loaded_asset(seq,False)
    print('FLOWASSET',seq.get_path_name(),seq.get_play_length())
    bounds=evaluate(seq)
    out=folder/(anim_name+'.fbx')
    opt=setp(u.FbxExportOption(),export_preview_mesh=False,ascii=False)
    task=setp(u.AssetExportTask(),object=seq,filename=str(out),automated=True,prompt=False,
              replace_identical=False,exporter=u.AnimSequenceExporterFBX(),options=opt)
    assert u.Exporter.run_asset_export_task(task) and out.stat().st_size>1024,str(task.get_editor_property('errors'))
    print('FLOWFBX',out,out.stat().st_size)
    make_level(mesh,seq,bounds)
    result=dict(asset=asset,level=level,fbx=out.name,frames=spec['frames'],seconds=seq.get_play_length(),
                skeleton=skeleton.get_path_name(),mesh=mesh.get_path_name(),bounds=bounds,engine=u.SystemLibrary.get_engine_version())
    (folder/'bake.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('FLOWBRIDGE_DONE',asset,level)

try:
    main()
except Exception:
    (folder/'ue-error.txt').write_text(traceback.format_exc(),encoding='utf-8')
    raise
