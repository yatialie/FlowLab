"""Build or verify a local-only requirement list against a game handover and delivery.

No project paths, script paragraphs or acting directions are stored in this file.
The editorial breakdown is supplied locally via JSON on stdin for an initial build.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[4]
TARGET = BASE / 'Results/UI09/Imports/morning.json'
STAGES = ('plan', 'capture', 'solve', 'retarget', 'interaction', 'ue', 'review')
LABELS = ('需求与拍摄要求','UE 模拟或实采','识别','角色适配','交互','UE 实机','验收交付')
OPENING_NOTE = '参考片无声，开场黑屏约 3 秒，随后画面逐渐亮起。'


def rows(path, delimiter=','):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def table_titles(docx):
    with ZipFile(docx) as z:
        contents=ET.fromstring(z.read('word/document.xml'))
    titles={}
    for row in contents.findall('.//{*}tr'):
        cells=row.findall('./{*}tc')
        if len(cells)!=3:
            continue
        title=''.join(t.text or '' for t in cells[0].findall('.//{*}t'))
        match=re.fullmatch(r'(\d{2})\s+(.+)',title.strip())
        if match:
            titles[match[1]]=match[2]
    return titles


def load_sources(package, handover):
    tests=package/'实测'
    clock=rows(tests/'全44场时间.csv')
    shots=rows(tests/'全程/Scenes.tsv','\t')
    table=table_titles(handover)
    assert len(clock)==len(shots)==len(table)==44
    for n,(a,b) in enumerate(zip(clock,shots),1):
        key=f'{n:02d}'
        assert key==a['场次']==b['scene']
        assert a['第六稿场名']==table[key], (key,a['第六稿场名'],table[key])
        assert abs(float(a['秒'])-float(b['video']))<.002
    checks=rows(tests/'全程/Checks.csv')
    assert any(x['detail']=='01-44 visited' and x['result']=='PASS' for x in checks)
    assert (package/'录像/清晨全程.mp4').is_file()
    report=(package/'验收记录.txt').read_text('utf-8-sig')
    assert all('T'+str(x) in report for x in range(1,7))
    return clock


def build(clock, listing):
    requirements=[]
    assert len(listing)==len(clock)
    for row,entry in zip(clock,listing):
        code=row['场次']
        assert entry['number']==code
        title=entry['title']
        actions=[]
        for ix,part in enumerate(entry['items'],1):
            plan=part['note']
            input_text=(f"{part['mode']}。{plan}｜第六稿交接书第 {code} 场 · "
                        f"Morning59《清晨全程》{row['录像时间']} 入场。")
            notes=[f"第六稿交接书第 {code} 场「{row['第六稿场名']}」。{plan}",
                   '已有试玩录像供参考，新动作尚未单独采集。',
                   '未核实该动作的独立识别结果。','未核实该动作的新角色适配。',plan,
                   f"既有试玩含本场，入口 {row['录像时间']}。{entry['test']}",
                   '旧版场次覆盖与流程测试不计入动作成品验收。']
            if code=='01':
                input_text=OPENING_NOTE+input_text
                notes[1]=OPENING_NOTE+notes[1]
            steps=[dict(id=k,title=v,status='已完成' if k=='plan' else '待规划',
                        acceptance='未决',note=note) for k,v,note in zip(STAGES,LABELS,notes)]
            actions.append(dict(id=f'morning-{code}-{ix:02}',title=part['title'],owner='',stage='capture',
                        status='待规划',acceptance='未决',blocker='',blockedSince='',next=part['next'],
                        updatedAt='',source='catalog',input=input_text,jobIds=[],steps=steps,conditions=[],
                        evidence=[],issues=[],version=1,history=[]))
        requirements.append(dict(id='object01-cup' if code=='08' else f'morning-{code}',
                project=entry['project'],scene=code+' · '+entry['place'],title=title,
                priority='中',source='catalog',actions=actions))
    return {'requirements':requirements}


def verify(data,clock):
    requirements=data['requirements']
    assert len(requirements)==len(clock)
    ids=set()
    actions=[]
    for unit,row in zip(requirements,clock):
        code=row['场次']
        assert unit['scene'].startswith(code+' · ')
        assert unit['id']==('object01-cup' if code=='08' else 'morning-'+code)
        assert unit['id'] not in ids and unit['actions']
        ids.add(unit['id'])
        for i,action in enumerate(unit['actions'],1):
            assert action['id']==f'morning-{code}-{i:02}'
            assert action['id'] not in ids and action['id']!='object01-cup-take'
            ids.add(action['id'])
            assert not any(action[k] for k in ('owner','blocker','blockedSince','updatedAt','jobIds'))
            if action['evidence']:
                item,=action['evidence']
                assert item['kind']=='report' and item['group']=='morning-'+code
                assert item['fps']==60 and item['path']==f'Results/WorkflowReferences/Morning59/Scene{code}.mp4'
                assert (BASE/item['path']).is_file() and item['reference']
            assert action['acceptance']=='未决' and action['status']=='待规划'
            assert row['录像时间'] in action['input']
            if code=='01':
                assert action['input'].startswith(OPENING_NOTE)
                assert action['steps'][1]['note'].startswith(OPENING_NOTE)
            assert tuple(x['id'] for x in action['steps'])==STAGES
            assert all(x['acceptance']=='未决' for x in action['steps'])
            assert row['第六稿场名'] in action['steps'][0]['note']
            actions.append(action)
    print(f"Verified {len(requirements)} scenes, {len(actions)} unique actions. All unaccepted.")


def check_catalog(data):
    sys.path.insert(0,str(BASE/'Tools/Desktop/UI09'))
    import catalog
    import media
    state=catalog.collect(BASE)
    reg=media.Media(BASE)
    local={x['id']:x for r in data['requirements'] for x in r['actions']}
    uploaded={r['id'] for r in data['requirements']}
    live=[r for r in state['requirements'] if r['id'] in uploaded]
    assert len(live)==44
    seen=set()
    urls=set()
    for req in live:
        code=req['scene'][:2]
        for act in req['actions']:
            aid=act['id']
            assert aid not in seen
            seen.add(aid)
            if aid in local:
                assert all(local[aid][k]==act[k] for k in ['title','input','stage','status','acceptance','owner','steps'])
            refs=[v for v in act['evidence'] if v.get('group')=='morning-'+code]
            ref,=refs
            assert ref['kind']=='report' and ref['fps']==60
            assert ref['path']==f'Results/WorkflowReferences/Morning59/Scene{code}.mp4'
            reg.freeze(refs)
            ui=reg.public(ref)
            assert 'path' not in ui and not ui['missing'] and ui['media']=='video'
            urls.add(ui['url'])
    assert set(local)<=seen and seen-set(local)<={'object01-cup-take'} and len(urls)==44
    print(f'Catalog: {len(live)} scenes, {len(seen)} actions, {len(urls)} distinct local report videos.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('package',type=Path)
    p.add_argument('handover',type=Path)
    p.add_argument('--init',action='store_true',help='Accept local summary records on stdin. Refuse to overwrite.')
    p.add_argument('--check-catalog',action='store_true',help='Check the local dashboard after attaching references')
    args=p.parse_args()
    clock=load_sources(args.package,args.handover)
    if args.init:
        data=build(clock,json.load(sys.stdin))
        verify(data,clock)
        TARGET.parent.mkdir(parents=True,exist_ok=True)
        with TARGET.open('x',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,separators=(',',':'))
    else:
        data=json.loads(TARGET.read_text('utf-8-sig'))
        verify(data,clock)
    if args.check_catalog:
        check_catalog(data)


if __name__=='__main__':
    main()
