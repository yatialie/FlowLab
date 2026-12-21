"""Assemble the local evaluation report and the source snapshot. The report only reads completed jobs."""
from games import *
from independent import snapshot
from statistics import median
from pathlib import Path
from shutil import copy2
import json,csv,zipfile,hashlib,numpy as np
C=R/'Check'
get=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
fmt=lambda t:f'{t:.1f}' if t is not None else '—'
def game_info(k):
 src,rt,store,dest,m,folder=paths(k)
 return get(dest/'summary.json'),get(QA/(k+'-presence.json'))
def heading():
 doc=['# AutoHands 7 · 第一人称游戏动捕','',
 '[打开同步对比](Review.html)　·　[启动 UE 独立程序](02_UE.cmd)　·　[识别新视频](01_AutoHands.cmd)　·　[详细测试](测试报告.md)　·　[使用说明](使用说明.md)','',
 '## 建议先看','',
 '1. [BONEWORKS · 三分钟完整对比](Clips/Arcade-Compare.mp4) 从约 30 秒开始有较多抓取、换手和双手遮挡。[42.5 秒放大右手](Review.html#clip=0&frame=2550&view=right) 适合看两手重合的姿势，约 1 分 37 秒可见前景物件遮挡手指。','2. [Half-Life: Alyx · 两分钟暗光测试](Clips/Lab-Compare.mp4) [1 分 17.5 秒](Review.html#clip=1&frame=4650) 有较清楚的伸手操作。这一段有大量真实出画和漏检。未输出手势时，虚拟场景会保留背景。','3. 出现位置跳变时，按 I 找到下一段自动推算，按 E 检查自动标记，按 F 切换四分之一速度。可以拖动进度条，或按左右方向键逐帧查看。','',
 '两段共 18,000 帧。相同时间点的游戏录像和 UE 视口合成到同一帧，左右各 1920 × 1080，另有状态栏。UE 清洁画面为 2560 × 1440。时间轴为 60 fps，采用离屏固定步长采集，不代表实时渲染性能。原片按时间戳统一到 60 fps，不含音频。','',
 '| 动作文件 | UE 单画面 | 独立播放 | 可编辑源文件 |',
 '|---|---|---|---|']
 for key in titles:
  doc.append(f"| {titles[key]} | [UE 视频](Clips/{key}-UE.mp4) | [启动](Cases/{key}/Play.cmd) | [Blender](Cases/{key}/{key}.blend) · [FBX](Cases/{key}/{key}.fbx) · [逐指记录](Cases/{key}/finger_evidence.csv) |")
 doc+=['','## 结果怎么理解','',
 '新规则统一应用于视频。没有为单个视频添加姿势关键帧、手工补指、剪掉失败段落或按指定时刻摆放道具。基于学习的手型和姿势修正、运动一致性检查、短时补全、蒙皮与双手避让都是自动执行的。','',
 '原四段实录的相对指尖达标率从 63.1% 升至 87.2%。五段新实录为 80.1%。锁定流程后的第三组受控遮挡为 63.9%，其中部分靠前后帧推算。这里以手腕为原点，三维指尖误差小于 20 毫米即为达标。游戏没有逐指三维真值，因此不能套用这些百分比。','',
 '右侧只重建手和前臂，游戏道具和场景不进入求解。重度遮挡、机械手套、屏幕裁切和双手深度排序仍会导致漏检、错误弯曲和穿插。可用于动作提取与复查，精确道具交互仍需要额外验证。','',
 '安装入口为 C:\\FlowLab\\05_AutoHands.cmd。默认使用新版本，旧版入口为 C:\\FlowLab\\05_AutoHands_v6.cmd。两个工程分开，不修改已有游戏。打包播放器可从 Windows 文件夹直接启动，需要保留整个目录。','',
 '本机研究与非商业评估用途。请查看[来源与复现](来源与复现.md)。']
 (OUT/'先读我.md').write_text('\n'.join(doc)+'\n',encoding='utf8')
def benchmark():
 old=get(C/'Original4.json');new=get(C/'Fresh5.json');q=get(C/'covered.json');fresh=get(C/'final_mask_test.json')
 report=['# 手部识别、遮挡与重定向验证','',
 '[两段游戏实机对比](Review.html)　·　[原四段逐项评分](Checks/Original4.csv)　·　[五段新实录评分](Checks/Fresh5.csv)　·　[遮挡实验](Checks/covered.csv)','',
 '## 同一口径的指尖误差','',
 '每个单手帧以本侧手腕为原点，比较同一时刻、同侧同一指尖的三维距离。没有搜索最佳时移、旋转或缩放。设备手腕和目标指尖均须在画内、深度大于 5 厘米、置信度至少为 0.5，并要求单手至少八个关节满足条件。小于 20 毫米计为命中。普通实录表的分母包含合格参考点对应的漏检，缺失或纯补全不记为命中。误差分位数仅统计有匹配观测的样本。','',
 '| 参考片段 | 有效指尖 | 原生旧版 | 旧版换算关节定义 | 新版可播放轨迹 | 新版中位数 | 新版 95 分位 |','|---|---:|---:|---:|---:|---:|---:|']
 for dataset,keys,lab in [(old,['Zip','Desk','Braid','Domino','combined'],'原四段实录'),(new,['Dishes','Cloth','Board','Chopsticks','Blocks','combined'],'新五段实录')]:
  for key in keys:
   x=dataset[key];a=x['display'];b=x['old'];prior=x['old_map']
   name='**'+lab+'**' if key=='combined' else {'Zip':'取棋与摆棋','Desk':'整理桌面','Braid':'双手编绳','Domino':'多米诺'}.get(key,key)
   report.append(f"| {name} | {a['validTips']:,} | {b['tip20']:.1f}% | {prior['tip20']:.1f}% | {a['tip20']:.1f}% | {a['tipLocalMm']['median']:.1f} mm | {a['tipLocalMm']['p95']:.1f} mm |")
 report+=['',
 '63.1% 对应旧版直接输出。旧版另有一个只对设备关节定义做换算的诊断结果，为 76.9%。新版本使用学得的关节修正作为实际重定向输入。新旧分数差异中有一部分来自关节位置定义和手型校准，不能把全部差异解释为看见了更多隐藏手指。','',
 '两批实录均来自 EgoDex，设备参考也是 ARKit 估计值。测试中不会用设备文件来驱动手。原四段已经用于回归审查。新五段经过相同的图像处理，其中部分视频的固定窗口另用于受控遮挡实验，不应解释为完全独立的不同人群。视频内的连续帧也不是独立样本。','',
 '### 哪些改善传到了手模','',
 '| 项目 | 原版 | 新版 |','|---|---:|---:|']
 first=old['combined']['old'];now0=old['combined']['display']
 report+=[f"| 原四段，腕部相对指尖位置中位误差 | {first['tipLocalMm']['median']:.1f} mm | {now0['tipLocalMm']['median']:.1f} mm |",
 f"| 原四段，指根到指尖的方向中位误差 | {first['directionDegrees']['median']:.1f}° | {now0['directionDegrees']['median']:.1f}° |",
 f"| 原四段，指尖绝对位置中位误差 | {first['tipAbsoluteMm']['median']:.1f} mm | {now0['tipAbsoluteMm']['median']:.1f} mm |",
 f"| 原四段，拇指和食指间距小于等于 30 mm 的 F1 | {first['pinch']['f1']:.1f}% | {now0['pinch']['f1']:.1f}% |"]
 rig=get(C/'rig_comparison.json')['combined']
 for title,k,unit in [('重定向后，指尖相对位置','tipDistance','mm'),('重定向后，指根至指尖的方向','direction','°'),('重定向后，拇指和食指间距','gap','mm')]:
  report.append(f"| {title}中位误差 | {rig['before'][k]['median']:.2f} {unit} | {rig['new'][k]['median']:.2f} {unit} |")
 report+=['','重定向后以相同角色、相同参考样本、双方均有直接观测的时刻计算，移除求解时已经确定的角色比例。这里单独比较重定向阶段，未使用后续的弱轨迹显示筛选。原四段的绝对指尖位置没有改善，单目深度仍是主要限制。','',
 '## 遮挡时能还原多少','',
 '给输入视频添加按规则生成的遮挡物，保留原有参考数据。只统计原本可靠、投影落在遮挡物内部且距其边缘超过 4 像素的指尖。遮挡物位置、时间和形状不读取参考坐标。分母包含无法输出的样本。','',
 '| 遮挡实验 | 指尖样本 | 旧版含推算 | 旧版换算后含推算 | 新版当帧有手部候选 | 新版含推算 |','|---|---:|---:|---:|---:|---:|']
 for label,k in [('矩形，3–15 帧','Blindfold'),('移动椭圆，4–16 帧','Sweep')]:
  a=q[k]['old']['occluded'];b=q[k]['display']['occluded']
  report.append(f"| {label} | {a['direct']['eligible']} | {a['completed']['pck']:.1f}% | 未单列 | {b['direct']['pck']:.1f}% | {b['completed']['pck']:.1f}% |")
 a=fresh['original']['covered'];b=fresh['final']['covered'];alt=fresh['old_convention']['covered']
 report+=[f"| 新片旋转纹理遮挡，5–17 帧 | {a['count']} | {a['completedPercent']:.1f}% | {alt['completedPercent']:.1f}% | {b['directPercent']:.1f}% | **{b['completedPercent']:.1f}%** |",'',
 f"第三组 {b['count']} 个被挡指尖中，{b['hitsDirect']} 个来自当帧检出手的轨迹，另 {b['hitsTotal']-b['hitsDirect']} 个来自时序推算，合计 {b['hitsTotal']} 个达标。即使有当帧手部候选，指尖本身仍然被挡住。提升主要来自前后帧的时序补全。仅凭单帧仍难以还原被挡细节。",'',
 '前两组用于暴露过度筛选和时序补全问题，属于开发回归。第三组在代码和模型锁定后，从另外两段实录各取中间 720 帧，按固定种子生成会移动和旋转的带纹理遮挡。识别完成后才读取关节记录。详见 [锁定清单](Checks/heldout_lock.json)、[输出记录](Checks/heldout_end.json) 和 [分区统计](Checks/final_mask_test.json)。','',
 '## 手指变形与碰撞','',
 '用合成关节姿势训练一套静态蒙皮权重，同时约束压缩、拉伸、局部连续性和甲床位置。比较时固定同一副模型和同一条旧版动作轨迹，每七帧抽样一次，每只可用手抽查最多 2,700 条相同关节附近的网格边。与静止网格相比，长度变化超过 28% 记为较大伸缩。按采样数汇总，不把边数当成独立视频数。','',
 '| 固定动作 | 边采样 | 旧权重 | 新权重 |','|---|---:|---:|---:|']
 total=0;r0=r1=0
 for n in ['Tiles','Staple','Zip','Desk','Braid','Domino']:
  x=get(C/(n+'-strain.json'));m=x['before']['samples']
  calc=lambda row:100.*(row['collapsedFraction']+row['stretchedFraction'])
  before,after=calc(x['before']),calc(x['after']);total+=m;r0+=before*m;r1+=after*m
  report.append(f"| {n} | {m:,} | {before:.2f}% | {after:.2f}% |")
 report+=[f"| **总计** | {total:,} | **{r0/total:.2f}%** | **{r1/total:.2f}%** |",'',
 '网格分区检查不同手指、指甲、掌腕和双手间的交叠。不覆盖衣袖、单根手指内部、全部指缝连接面和道具。零计数不能证明所有画面完全正常。','',
 '## 游戏实机检查','',
 '取原始录像的第 2.5 秒，随后每 5 秒抽一次。先看原片，记录能辨认出的玩家手数，再与输出比较。排除手只露出极小一部分或画面难辨的样本。人工只做可见手数标记，未改动作。抽查已在开发时看过，不能作为盲测结论。','',
 '| 原录像 | 合计帧数 | 至少有一只手 | 两只手均有轨迹 | 均未输出 | 可判断样本的手数相符 | 整帧交叠 | 帧间交叠采样 |','|---|---:|---:|---:|---:|---:|---:|---:|']
 for k in titles:
  d,p=game_info(k);r=p['count']['output'];sub=sum(x['hitFrames']for x in d['between'] if x['offset']>0)
  report.append(f"| [{titles[k]}](Clips/{k}-Compare.mp4) | {d['frames']:,} | {r['anyHand']:,} | {r['both']:,} | {r['framesWithoutOutput'] if 'framesWithoutOutput' in r else d['frames']-r['anyHand']:,} | {r['match']}/{r['n']} | {d['intersections']} | {sub} |")
 report+=['','未输出包含真正出画、遮挡、漏检和不可靠轨迹被隐藏。手数相符也不证明左右手身份、位置或姿势正确。游戏画面没有三维标注，不能把实录上的毫米分数套用到游戏。','',
 '- BONEWORKS 的手数抽查从初始候选的 26/33 到最终输出的 27/33。新版有五次少算、一次多算。初步几何求解后检出 128 个交叠整帧。原有深度排序后余 29 帧。先进行受约束的双手平移，再做深度排序和退出过渡，最终未检出交叠整帧。整条流程最大位置修正约 40.8 毫米。','',
 '- Half-Life: Alyx 的手数抽查从初始候选的 13/21 到最终输出的 14/21。机械手套与暗光造成大量漏检。整条流程的最大位置修正约 43.5 毫米。暗光片有 265 个单手帧只靠纹理延续，未重新估计指节运动。播放器会显示这些区间。','',
 '对应检查见 [主片抽查](Checks/Arcade-presence.csv)、[暗光片抽查](Checks/Lab-presence.csv) 以及各段的 finger_evidence.csv。对比片从真实 UE 游戏视口固定步长采集。按原始时间戳取样至 60 fps，再逐帧与源图配对。每帧读取 66 根骨的运行位置和旋转。重开 Blender 工程、导入 FBX，每段抽查 31 个时刻，两段都做了独立程序正常计时回放。','',
 '最终记录见 [复核清单](Checks/Release.json)。处理流程和素材出处见 [复现说明](来源与复现.md)。']
 from report_detail import more
 report=more(report,OUT,QA,C)
 (OUT/'测试报告.md').write_text('\n'.join(report)+'\n',encoding='utf8')
