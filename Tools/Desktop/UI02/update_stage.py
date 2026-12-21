"""One-time upgrade for the two UI02 test levels created before dynamic lighting became the default."""
from pathlib import Path
import json
import os
import unreal as u

for key in os.environ['FLOW_STAGE_IDS'].split(','):
    assert len(key)==32 and key.isalnum()
    data=json.loads((Path(__file__).resolve().parents[3]/'Results/UI02'/key/'Manny/complete.json').read_text())
    level=data['level']
    assert level.startswith('/Game/FlowLab/') and level.endswith(key[:12])
    world=u.EditorLoadingAndSavingUtils.load_map(level)
    assert world
    lights=[a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
            if isinstance(a,(u.DirectionalLight,u.RectLight))]
    assert len(lights)==4
    for a in lights:
        a.get_component_by_class(u.LightComponent).set_mobility(u.ComponentMobility.MOVABLE)
    assert u.EditorLoadingAndSavingUtils.save_map(world,level)
    print('DYNAMIC_LIGHTS',level)
