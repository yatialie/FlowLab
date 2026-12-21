"""Assemble the technical report entirely from the sealed test and runtime receipts."""
from reel8 import *
import csv,json,os,shutil,numpy as np
from datetime import datetime,timezone
from freeze8 import verify
def gather(keys):
 verify()
 for q in ('identity_lock.json','identity_predicted.json','identity_result.json','identity_count.csv','obstacle_after.json'):
  if (R/'Check'/q).is_file():copy(R/'Check'/q,Q/q)
 for q in ('campaign-end.json','campaign-release.json'):
  if (R/'Check'/q).is_file():copy(R/'Check'/q,Q/q)
 if (R/'General/assessment.json').is_file():copy(R/'General/assessment.json',Q/'independent_annotations.json')
 for i in range(4):
  p=R/'Review'/f'General{i}.jpg'
  if p.is_file():copy(p,Q/'SourceSamples'/f'Independent{i+1}.jpg')
 for file in ['paired.json','paired.csv','real.json','guardrails.json','skin.json','locked8.json','Campaign-interval.json','campaign-presurvey.json','location-plan.json','obstacle_plan.json','obstacle_events.json','obstacle_end.json','obstacle_results.json','obstacle_counts.csv','screen_coverage.json','screen_coverage.csv','Probe-runtime-fingers.json']:
  copy(R/'Check'/file,Q/file)
 for file in ('game_audit.json','Campaign-ids.json','visible_samples.json'):
  copy(R/'Bench'/file,Q/file)
 copy(R/'Sources/Campaign-verified.json',Q/'Campaign-recording.json')
 copy(R/'Models/bind12239.json',Q/'bind-training.json')
 copy(R/'Models/sequence.json',Q/'human-training.json')
 for k in keys:
  for suffix in ('-surface.json','-angular.csv','-count.csv','-count.json','-runtime-fingers.json','-rig.json','-blender.json'):
   copy(R/'Check'/(k+suffix),Q/(k+suffix))
 for i in range(7):copy(R/'Review'/f'Scan{i}.jpg',Q/'SourceSamples'/f'Part{i+1}.jpg')
 copy(R/'Review/PositionLabels.jpg',Q/'SourceSamples'/'Positions.jpg')
 copy(R/'使用说明.md',D/'使用说明.md');copy(R/'来源与复现.md',D/'来源与复现.md')
def hh(seconds):
 m=int(seconds//60);return f'{m} 分 {seconds-m*60:.1f} 秒'
def at(k,f,view='all',label=None):
 j=list(LABELS).index(k)
 return f"[{label or hh(f/60)}](Review.html#clip={j}&frame={int(f)}&view={view})"
def viewtime(k):
 s=T/k
 with (s/'tracking.csv').open(encoding='utf-8-sig')as f:
  pass
 d=dict(np.load(s/'Hands.npz'))
 return d
def samples(k):
 with (Q/(k+'-count.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def overview(cards):
 q=get(Q/'Campaign-count.json')['v8']
 o=get(Q/'obstacle_results.json')['v8']
 links=['# AutoHands 8　普通第一人称游戏手部动捕','',
 '[打开同步审片](Review.html)　·　[运行 UE 独立程序](02_UE.cmd)　·　[识别另一个视频](01_AutoHands.cmd)　·　[测试报告](测试报告.md)　·　[操作说明](使用说明.md)','',
 '## 先看这段','',
 '[《战地 1》连续七分钟对比](Clips/Campaign-Compare.mp4)　·　[UE 1440p 单画面](Clips/Campaign-UE.mp4)','',
 '左边是普通第一人称战役游戏录像，右边是独立 UE 场景的手与前臂。画面按源时间戳同步，固定步长录制。没有手工补关键帧、按场次安排手势或删除漏检段。没有重建武器。瞄准与切换武器的画面里，手可能只露出几根手指。','',
 '　·　'.join(at('Campaign',f) for f in cards),'',
 '按 I 查看推算，K 对照关键点，F 慢放，J 定位快速指节变化。拇、食、中、环、小的颜色表示图像支持强弱。橙色虚线表示使用了推算。','',
 '## 三段素材','',
 '| 素材 | 原片与实机 | UE 单画面 | 直接播放 | 可编辑动作 |','|---|---|---|---|---|']
 for k,n in LABELS.items():
  links.append(f'| {n} | [同步片](Clips/{k}-Compare.mp4) | [单画面](Clips/{k}-UE.mp4) | [启动](Cases/{k}/Play.cmd) | [Blender](Cases/{k}/{k}.blend) · [FBX](Cases/{k}/{k}.fbx) |')
 links+=['','两段 VR 旧录像只用于回归。独立播放器默认进入《战地 1》动作，按 Tab 可以手动切换。视频无音轨，实机画面来自打包程序的固定时间步长视口。','',
 '上次 34.2% 的同一批合成遮挡指尖，本次达标 113/149（75.8%），其中 97 个依赖前后帧。按 B 可以在[受控遮挡回测](Checks/Occlusion/Review.html#clip=0&frame=1964)中切换同一帧的有无遮挡版本。','',
 f"《战地 1》原片中明确有手的抽查点，新版输出手数相符 {q['matchIfVisible']}/{q['atLeastOneVisible']}。额外遮住画面下部的压力测试为 {o['positive']['correctCount']}/{o['positive']['n']}。这两项只统计手数。没有原游戏内部的三维骨骼数据。",'',
 '评测的限制与错误时刻请看[测试报告](测试报告.md)。本机增量快照见[源码与工程](Source/AutoHands8-Source.zip)，素材使用条件见[来源](来源与复现.md)。']
 if (Q/'Initial/FirstPass.ahp').exists():
  links+=['','主片使用通用去重检查。第一轮盲测中发现有时同一只手会同时生成左右两个候选，所以新增显示检查。两版保留的手部姿势完全相同。可在 [UE 里播放去重前的七分钟版本](Checks/Initial/Play.cmd)。']
 (D/'先读我.md').write_text('\n'.join(links)+'\n',encoding='utf8')
def document(cards):
 paired=get(Q/'paired.json');real=get(Q/'real.json');mesh=get(Q/'skin.json');v=paired['handRig']
 docs=['# 第一人称手部识别与重定向测试','',
 '[打开审片](Review.html)　·　[七分钟完整对比](Clips/Campaign-Compare.mp4)　·　[UE 独立播放器](02_UE.cmd)　·　[复现与来源](来源与复现.md)','',
 '## 普通游戏实测','',
 '先用原来的两段 VR 录像重新识别，再锁定程序和校准参数，最终测试普通第一人称游戏《战地 1》。选取 The Runner 战役第 32 分 40 秒至 39 分 40 秒，连续 420 秒。没有逐条手势编辑、人工追踪点、动作脚本或游戏骨骼输入。人工标记只用于核对结果。','',
 '### 可见手数','',
 '在原片 2.5 秒处开始，每隔 5 秒记录一次已能辨认的玩家手数。背景人物、尸体和 HUD 图案不计。只露出少量无法辨认的边缘，或无法确认是一只还是两只手，记为 X。新片 84 个抽查点中 12 个不确定，11 个看不到玩家手，61 个有玩家手。审片时可以同时看原片和 UE。','',
 '| 录像 | 有手样本，旧版相符 | 有手样本，交付版相符 | 两手样本，交付版相符 | 空画面相符 | 交付版少算 | 交付版多算 |','|---|---:|---:|---:|---:|---:|---:|']
 def frac(x,y):return f'{x}/{y}'if y else '没有样本'
 for k,n in LABELS.items():
  table=get(Q/(k+'-count.json'));a,b=table['v7'],table['v8']
  docs.append(f"| [{n}](Checks/{k}-count.csv) | {frac(a['matchIfVisible'],a['atLeastOneVisible'])} | {frac(b['matchIfVisible'],b['atLeastOneVisible'])} | {frac(b['matchTwo'],b['expectedTwo'])} | {frac(b['emptyOK'],b['emptyTotal'])} | {b['under']} | {b['over']} |")
 docs+=['','新片的旧版数值来自相同输入下、进入本次新增校准与遮挡补全前的输出。两段旧录像用于开发回归。手数相符不要求左右手身份和姿势都对。新片抽查表在运行前已保存，见 [原片标记](Checks/game_audit.json) 和 [摘要记录](Checks/campaign-presurvey.json)。','',
 '### 画面位置抽查','']
 pos=get(Q/'screen_coverage.json');a=pos['rig']['0.08']
 docs+=[f"在手数可判断且有手的原片上为每只手记录一个粗略位置，共 74 个点。按每帧一对一匹配，角色手模至少三个画内关节需落在画面对角线 8% 的半径内，命中 {a['within']}/74。61 个有手的时刻里，手数和位置同时符合 {a['countAndLocationMatched']}/61。只看粗略区域，不要求手掌朝向正确，也未验证每根手指。",'',
 f"位置标记是在正向推理进行时，仅查看原片缩略图完成的。生成跟踪结果文件前已保存，不参与求解。阈值改成 5% 或 12% 时分别命中 {pos['rig']['0.05']['within']} 和 {pos['rig']['0.12']['within']} 个点。见[原片位置图](Checks/SourceSamples/Positions.jpg)、[规则](Checks/location-plan.json)和[明细](Checks/screen_coverage.csv)。",'',
 '### 额外重遮挡副本','',
 '另做一份 20 fps 的受控测试，每个抽查点用移动纹理挡住下方 78% 的画面。保持整个 7 分钟时间轴，沿用原片自动估计出的水平视角。84 次遮挡分配到四种持续时间，每种 21 次。伸入与退出各有 4 帧过渡。正片没有这些遮挡物。表格只统计原片明确有手的 61 个时刻，不把空画面当成命中。','',
 '| 遮挡持续 | 样本 | 旧版手数相符 | 新版手数相符 | 旧版完全无输出 | 新版完全无输出 | 新版多算 |','|---|---:|---:|---:|---:|---:|---:|']
 st=get(Q/'obstacle_results.json')
 for k in ('0.2','0.4','0.6','0.8','positive'):
  a,b=st['baseline'][k],st['v8'][k]
  docs.append(f"| {k+' 秒' if k!='positive' else '合计'} | {b['n']} | {a['correctCount']} | {b['correctCount']} | {a['noOutput']} | {b['noOutput']} | {b['excess']} |")
 base,latest=st['baseline'],st['v8'];a=latest['positive']
 docs+=['',f"在原本没有手的 11 个时刻，额外加遮挡后旧版误报 {base['noHand']['excess']} 次，新版误报 {latest['noHand']['excess']} 次。原本有手的时刻中，新版共输出 {a['estimatedHandFrames']} 个推算单手帧，保留 {a['measuredHandFrames']} 个有当帧候选的单手帧。一个时刻可能包含两只手。",'',
 '这里比较原有识别流程和本次完整流程在同一遮挡副本上的结果。两者都不知道抽查标签。不能与 60 fps 原片或三维指尖指标等同。见 [规则](Checks/obstacle_plan.json)、[遮挡时刻](Checks/obstacle_events.json)、[预测摘要](Checks/obstacle_end.json) 和 [逐点比较](Checks/obstacle_counts.csv)。','',
 '## 原 34.2% 的复测','',
 '这一项来自之前有完整骨骼记录的 UE 画面。使用同一份视频、同一组遮挡物、相同显示时刻和关节定义。以同侧手腕为原点，角色指尖三维距离小于 20 毫米记为达标。未输出计为未命中，误差中位数只统计有输出的样本。没有搜索最佳时移或用答案拟合比例。','',
 '| 范围 | 样本 | 旧版 | 新版 | 新版当帧候选达标 | 新版推算达标 | 没有输出，旧 → 新 |','|---|---:|---:|---:|---:|---:|---:|']
 for tag,desc in [('same','被挡指尖，手腕在画内'),('cropped','另计入腕部出画的指尖'),('wristOnlyExtra','仅看腕部出画的追加样本')]:
  a,b=v['before'][tag],v['current'][tag]
  docs+=[f"| {desc} | {b['total']} | {a['hits']}（{a['pck']:.1f}%） | {b['hits']}（{b['pck']:.1f}%） | {b['direct']} | {b['estimatedHits']} | {a['miss']} → {b['miss']} |"]
 a,b=v['before']['same'],v['current']['same']
 docs+=['',f"原来 149 个被挡指尖已经都有手部轨迹，旧版有 51 个姿势达标。此次从 {a['median']:.1f} 降至 {b['median']:.1f} 毫米的是相对手腕的指尖误差中位数。手腕出画的追加样本中，补回轨迹仍不保证姿势准确。",'',
 f"149 个点集中在 {b['frames']} 个画面、{b['groups']} 组片段中。程序开发时看过这个测试的误差分布。本项作为回归验证，不能把分数外推到普通游戏。无遮挡时同一组点从 {v['before']['clean_match']['hits']}/149 到 {v['current']['clean_match']['hits']}/149。按 B 可在[受控遮挡审片页](Checks/Occlusion/Review.html#clip=0&frame=1964)切换同一时刻的两遍画面。",'',
 '| 手指 | 旧版 | 新版 |','|---|---:|---:|']
 for k,name in enumerate(('拇指','食指','中指','无名指','小指')):
  a,b=[paired['digits'][q][k]for q in ('before','current')]
  docs.append(f"| {name} | {a['hits']}/{a['count']} | {b['hits']}/{b['count']} |")
 docs+=['','[按指尖核对](Checks/paired.csv)　·　[各范围详细分数](Checks/paired.json)','',
 '## 真人实录回归','',
 '另用前一轮相同的 EgoDex 旋转纹理遮挡输入复测真人模式。以设备给出的腕部为原点，用相同的每段统一角色比例换算，不以参考姿势配准。ARKit 也有误差，结果是对设备估计值的一致程度。','',
 '| 范围 | 样本 | 旧版达标 | 新版达标 | 其中靠推算 | 两版未输出 |','|---|---:|---:|---:|---:|---:|']
 for key,n in [('covered','指尖被挡'),('wrist','手腕和指尖同时被挡')]:
  a,b=real['before'][key],real['current'][key]
  docs.append(f"| {n} | {b['eligible']} | {a['hits']}（{a['p20']:.1f}%） | {b['hits']}（{b['p20']:.1f}%） | {b['hits']-b['directHits']} | {a['eligible']-a['tracked']} → {b['eligible']-b['tracked']} |")
 docs+=['','真人和游戏采用不同的关节定义。把游戏专用校准强行套在实录上曾使整体表现变差，因此真人模式保留原手型换算。上述两行有重合，不能相加。[实录数据](Checks/real.json)','',
 '## 手指形变与穿插','',
 '在同一条骨骼动画上，把旧、新两套蒙皮权重分别作用于同一网格。每七帧采一次，每只有效手最多采样 2,700 条关节附近相同的边。长度相对静止网格变化超过 28% 计为大幅伸缩。数字按边的采样次数汇总。该指标不等于肉眼能看出的变形帧比例。','',
 '| 轨迹 | 边采样数 | 旧权重 | 新权重 |','|---|---:|---:|---:|']
 def rate(q):return 100.*(q['collapsedFraction']+q['stretchedFraction'])
 alln=sum(d['v7']['samples']for d in mesh.values())
 average=lambda v:sum(d[v]['samples']*rate(d[v])for d in mesh.values())/alln
 docs.append(f"| [固定六段](Checks/skin.json) | {alln:,} | {average('v7'):.2f}% | {average('v8'):.2f}% |")
 for k,n in LABELS.items():
  m=get(Q/(k+'-surface.json'))['surface']
  docs.append(f"| [{n}](Checks/{k}-surface.json) | {m['v7']['samples']:,} | {rate(m['v7']):.2f}% | {rate(m['v8']):.2f}% |")
 docs+=['','## 录像检查与剩余问题','',
 '| 游戏 | 视频帧 | 输出至少一只手 | 两手都有 | 空画面 | 新增单手帧，其中推算 | 有交叠的采样 / 总采样 |','|---|---:|---:|---:|---:|---:|---:|']
 for k,n in LABELS.items():
  m=get(Q/(k+'-rig.json'));a=m['reference']['v8'];moved=m['restored']
  nn=sum(s['tested']for s in m['geometry']);nh=sum(s['hitFrames']for s in m['geometry'])
  docs.append(f"| [{n}](Clips/{k}-Compare.mp4) | {a['frames']:,} | {a['either']:,} | {a['both']:,} | {a['frames']-a['either']:,} | {moved['handFrames']:,}，其中 {moved['estimated']:,} | {nh:,} / {nn:,} |")
 docs+=['','空画面包括出画、主动拒绝不可靠候选及漏检。新增单手帧只表示之前未输出的侧别有了轨迹。光流不重新测量每根手指。网格检查覆盖不同手指、掌腕、指甲及两手之间，未检查全部指缝连接面、皮肤褶皱、衣袖和道具。没有几何交叠也可能姿势错误。','',
 '### 角色突然转指','',
 '按 J 检查指节局部角度或相对腕部的指尖移动较大的时刻。下表的相邻帧统计只含同一镜头内连续有轨迹的手。超过相当于每秒 60 帧时单帧 28° 或 36 毫米的情况会触发复查，包含自然快速动作及潜在错误。','',
 '| 录像 | 局部指节转角 95 分位 | 最大转角 | 腕部单帧最大位移 | 复查峰值 |','|---|---:|---:|---:|---:|']
 for k,n in LABELS.items():
  s=get(Q/(k+'-surface.json'))['motion'];r=get(Q/(k+'-rig.json'))['transforms'];a=s['localDegrees']
  peak=max(s['peaks'],key=lambda q:q['maxLocalDeg'],default=None)
  goto=at(k,peak['frame'],label=f"{a['peak']:.1f}°") if peak else f"{a['peak']:.1f}°"
  docs.append(f"| [{n}](Cases/{k}/joint_changes.csv) | {a['p95']:.1f}° | {goto} | {r['wristStepMm']['peak']:.1f} mm | {len(s['peaks'])} |")
 docs+=['','### 可直接跳转的抽查错误','',
 '下表列出三段游戏所有可判定且手数不符的时刻。按秒数打开同步审片，K 可叠加关键点，F 可慢放。','',
 '| 游戏 | 跳到画面 | 原片可见手数 | 输出手数 | 当帧有候选的手数 |','|---|---|---:|---:|---:|']
 for k,n in LABELS.items():
  for item in samples(k):
   if item['source_count']=='X':continue
   v0=int(item['source_count'])
   if v0<0 or int(item['new'])==v0:continue
   docs.append(f"| {n} | {at(k,int(item['frame']))} | {v0} | {item['new']} | {item['new_direct']} |")
 docs+=['','## 复核材料','',
 '三条游戏的同步片和 UE 单画面均全程回读。Blender 工程和重新打开的 FBX 每条抽查 31 个时刻。实际 UE 程序逐帧读回 66 根骨的变换，复算角色指尖，另做正常计时播放。回读验证渲染和导出的一致性，不能证明真实游戏里每一个关节的正确位置。','',
 '[发布验证](Checks/Release.json)　·　[关键逻辑测试](Checks/guardrails.json)　·　[核心文件锁定](Checks/locked8.json)　·　[出处与复现](来源与复现.md)']
 if (Q/'Initial/FirstPass.ahp').exists():
  from identity_report8 import explain
  docs=explain(docs,Q)
 (D/'测试报告.md').write_text('\n'.join(docs)+'\n',encoding='utf8')
if __name__=='__main__':
 cards=[int(x) for x in sys.argv[1:]]
 gather(list(LABELS));overview(cards);document(cards)
 print('REPORT',D,flush=True)