"""Build a self-contained offline review shell around the validated local clips."""
import json,csv,hashlib,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[4]
results=root/'Results/Object01'
dst=root/'Deliveries/FlowLab-Object01'
clips=dst/'Clips'
D={}
def rows(path):return list(csv.DictReader(path.open(encoding='utf-8-sig')))
def source(label):
    path=results/'Capture'/('S1-'+label)/'timeline.csv'
    timeline=rows(path)
    return ''.join(dict(detected='2',inferred='1',missing='0')[t['right']] for t in timeline)
def add(k,group,name,left,right,desc,what,limit,pins,hand=None,phase=None,span=(37,82),opening=58):
    if not (clips/(k+'.mp4')).exists():return
    n=284 if group==2 else 180 if group==3 else 174
    if hand:assert len(hand)==n
    if phase:assert len(phase)==n
    D[k]=dict(group=group,name=name,left=left,right=right,desc=desc,what=what,limit=limit,pins=pins,n=n,
        hand=hand,phase=phase,start=span[0],end=span[1],open=opening,fps=60 if group==3 else 30)
std=[[42,'伸手'],[46,'原片贴架'],[49,'原片承接'],[60,'提起'],[76,'手将离开'],[89,'缺失段']]
for key,cam,prompt in [
    ('A','第一人称','架杆遮住右手，F49 切到持有时原手腕一帧移动约 6.54 厘米。手部出画和漏检都保留在片中。'),
    ('B','固定侧面','从手背一侧看，F46 手指与搁板重叠，之后从把手附近拿起牙缸。F74–75 有可疑左手输出。'),
    ('C','固定反侧','从手掌一侧看杯壁、指尖与架杆。提起后手先离开画面，继续回放可见缺失。')]:
    add('S1-'+key,0,key+'  '+cam,'原 UE 08 场 · '+cam,'FlowLab 8.2 · 独立 UE 手模','174 帧　30 fps　单机独立识别',prompt,
        '原演出由已有游戏程序驱动。右侧只使用无界面录像与视场设置，未恢复牙缸或原场景。右侧的位置、手型和原片可直接对照。',std,source(key))
for key,name,desc in [
    ('Normal','A · 原位','杯高 10.6 cm　口径 8.68 cm'),
    ('Small','缩小杯径','半径 × 0.8　高度不变'),
    ('Offset','改变位置','前移 3.5 cm　右移 5 cm'),
    ('Both','缩小并移动','半径 × 0.8　另加位置偏移'),
    ('Reverse','反面看四指','与 A 原位同一动作　反打'),
    ('Side','侧面看拇指','与 A 原位同一动作　侧机'),
    ('B','B · 侧机驱动','B 单机识别　标准杯'),
    ('BC','B + C · 双机','B、C 合并　标准杯')]:
    k='S2-'+key
    if not (clips/(k+'.mp4')).exists():continue
    job='B' if key in ('B','BC') else 'A'
    table=rows(results/'UE'/k/'runtime.csv')
    phase=[{'-1':'事件未知','0':'接近','1':'握紧候选','2':'持握约束','3':'松开','4':'静止'}[t['phase']] for t in table]
    grip=next(i for i,t in enumerate(table) if t['phase']=='2')
    hand=source(job) if key!='BC' else ''.join(str(max(int(b),int(c))) for b,c in zip(source('B'),source('C')))
    note='源片手靠近杯柄，目标改为右手包握杯身。保留视频里的出手时段和部分手指变化，逐步混合目标握姿；持有时固定手与杯子的相对关系。'
    if key=='BC':
        note='左边显示 B，右边联合 B 和 C 的手部和杯子画面。双机结合估计的轨迹控制杯子升降，水平方向统一到目标场景，朝向保持直立。'
    limit='视频内可见的手指运动只影响部分帧。杯子来自目标模型，轨迹受握持规则限制。未知段保留停杯和缺手，不能据此判定松手。'
    if key=='Reverse':limit='镜头背后是简化试验台的边界。检查四指、杯口和杯底，缝隙与小范围穿插均需独立量测。'
    if key in ('B','BC'):
        lost=75 if key=='B' else 79
        height=float(table[lost]['cz'])
        gap='杯底中心高 5.85 厘米，倾斜后最低边缘距桌面约 5.71 厘米' if key=='B' else '牙缸直立，杯底距桌面约 3.40 厘米'
        limit=f'失败段从 F{lost} 开始。手消失后牙缸悬空，{gap}。持有中断，无法确认松开或放下。原片与此次迁移均未覆盖完整拿放。'
        for i in range(lost,len(phase)):phase[i]='持有未结束 · 手丢失，杯悬空'
    add(k,1,name,'原 UE 08 场 · '+job+' 机','目标 UE · '+name+' / 程序握姿',desc,note.replace('；','。'),limit,
        [[45,'接近'],[49,'源片承接'],[grip,'启用约束'],[60,'提起'],[74,'证据变化'],[lost,'悬空失败'] if key in ('B','BC') else [77,'缺手段']],hand,phase)
for size,name in [('Normal','原位标准杯'),('Small','缩小并移动')]:
    k='R1-'+size
    if not (clips/(k+'.mp4')).exists():continue
    table=rows(results/'UE'/k/'runtime.csv')
    phase=[('暂停' if int(t['paused']) else ['待命','拿取','持杯','放回'][int(t['phase'])]) for t in table]
    add(k,2,name,'UE 交互样机 · '+name,'','284 帧　30 fps　受控演示',
        '双击同目录 Play.cmd 进入实时操作。E 拿起或放回，V 换视角，1 / 2 待命时切杯，空格暂停，右键拖动观察，R 复位，Esc 退出。',
        '这是一段独立程序测试。定时调用与键盘相同的动作处理逻辑，演示两次拿放、重复触发、暂停和恢复。没有使用原片时序。',
        [[8,'开始'],[36,'拿住'],[65,'切侧面'],[74,'暂停时重复按键'],[90,'反面'],[135,'放回'],[173,'再次拿取']],None,phase,(0,164),60)
add('S1-Torch',3,'原生动画对照','北岭 07 · 已有手电动画','FlowLab 8.2 · 独立 UE 手模','180 帧　60 fps　连续 3 秒','原 UE 动画取连续 180 帧。开头 29 帧无右手输出，F29 起有直接检出。','只比较手部。手电筒本身与物体运动没有拷入右边，视场由 RGB 估计。',[[0,'开头'],[28,'无输出'],[29,'第一次检出'],[90,'中段'],[165,'片尾']],source('Torch'),None,(23,179),80)
assert 'S2-Normal' in D
(dst/'Review.html').write_text((here/'review.html').read_text('utf8').replace('__DATA__',json.dumps(D,ensure_ascii=False,separators=(',',':'))),'utf8')
(dst/'Play.cmd').write_text((here.parent/'Play.cmd').read_text('ascii'),'ascii',newline='\r\n')
for j in ['A','B','BC']:
    (dst/('Replay-'+j+'.cmd')).write_text('@echo off\ncall "%~dp0Play.cmd" '+j+'\n','ascii',newline='\r\n')
print(list(D))
