"""Evaluation tables are calculated from recorded results, separate from any inference entry point."""
from pathlib import Path
import numpy as np,json,csv
def data(x):return json.loads(x.read_text(encoding='utf8'))
def more(page,out,qa,c):
 fit=data(c/'Original4.json')['combined']['display']['byTip']
 fresh=data(c/'Fresh5.json')['combined']['display']['byTip']
 a=data(c/'digits.json')
 detail=['### 哪些指尖还需要检查','',
 '| 手指 | 原四段实录 | 新五段实录 | 旋转遮挡中的达标数 | 其中靠推算达标 | 遮挡物经过次数 |','|---|---:|---:|---:|---:|---:|']
 for j,k in enumerate(['拇指','食指','中指','无名指','小指']):
  row=a[fit[j]['name']]['display']
  detail+=[f"| {k} | {fit[j]['within20']:.1f}% | {fresh[j]['within20']:.1f}% | {row['hitsTotal']}/{row['count']}（{row['completedPercent']:.1f}%） | {row['hitsEstimated']} | {row['bursts']} |"]
 detail+=['','前两列仅统计有当帧手部候选的命中。旋转遮挡列包含推算。无名指和小指的样本来自很少几次遮挡，连续帧相关，无法据此给不同手指定一个固定的准确率。详细结果见 [按指尖与遮挡长短分组](Checks/digits.csv)。','']
 rg=data(c/'rig_mask_test.json')
 detail+=['### 换成固定手模以后','',
 '两套重定向流程分别使用自己的固定角色、骨长和网格约束。对同一个被挡指尖，用角色的正向运动学算出指尖相对腕部的位置，再换回求解时的统一比例。这里检查骨架的指尖端点，未测皮肤表面接触。全部符合条件的参考点都进入分母。','',
 '| 受控条件 | 样本 | 旧版重定向后 | 新版重定向后 | 新版达标数 | 其中靠时序推算 |','|---|---:|---:|---:|---:|---:|']
 for label,k in [('指尖被挡','occluded'),('指尖和手腕同时被挡','bothHidden')]:
  old,new=rg['before'][k],rg['current'][k]
  detail +=[f"| {label} | {new['count']} | {old['rate']:.1f}% | {new['rate']:.1f}% | {new['hits']} | {new['hits']-new['directHits']} |"]
 detail+=['','[手模复核](Checks/rig_mask_test.json) 中，腕和指尖一起被挡时，213 个达标样本有 195 个依赖前后帧推算。物体如果一直遮住手，软件没有足够信息还原真实指法。','']
 pos=page.index('## 手指变形与碰撞');page[pos:pos]=detail
 i=page.index('## 游戏实机检查')
 page[i:i]=['### 双手互相遮挡与退场','',
 '对仍然交叠的双手，程序沿不同方向搜索两个大小相同、方向相反的位移。先满足图像偏差和速度限制，再检查位移后的整个时段。手指关节角度、骨长、帧号和左右手有效性保持不变。只剩一只手时，让仍可见的手逐步撤回此前的避让量。两段视频都用这一套程序。','',
 '| 游戏 | 改进前单帧避让变化峰值 | 本轮峰值 | 双手同框时的平均避让量 | 整帧和帧间姿势共计 | 检出交叠 |','|---|---:|---:|---:|---:|---:|']
 tests=0
 for key,label in [('Arcade','BONEWORKS'),('Lab','Half-Life: Alyx')]:
  q=data(qa/(key+'-motion-options.json'));prior=next(iter(q.values()));final=q['Rechecked/delivery']
  checks=sum(u['tested']for u in final['overlaps']);tests+=checks
  row=f"| [{label}](Checks/{key}-motion-options.json) | {prior['avoidanceStepMm']['p100']:.1f} mm | {final['avoidanceStepMm']['p100']:.1f} mm | {prior['avoidanceMm']['mean']:.2f} → {final['avoidanceMm']['mean']:.2f} mm | {checks:,} | {sum(u['hitFrames']for u in final['overlaps'])} |"
  page.insert(i+6,row);i+=1
 page[i+6:i+6]=['',f'两段共检查 {tests:,} 个姿势。在每个镜头内，从整帧到下一帧前按八分之一帧采样。避让变化只统计相邻两帧均有同一只手轨迹的情况。平均避让量按两只手的关节点统计。改进前一栏采用本轮新增平移和退出过渡前的中间版本。上述数字不代表跟踪误差。','']
 for z in ('Arcade','Lab'):
  assert data(qa/(z+'-determinism.json'))['exact']
 pos=next(i for i,t in enumerate(page) if '对应检查见' in t)
 lines=['### 只看原画面里有玩家手的样本','',
 '按可辨认的玩家手数分组。空画面匹配不计入有手的两列。抽查只能判断预测轨迹数是否与原片手数相同。','',
 '| 片段 | 原片没有手 | 原片一只手 | 原片两只手 | 原片有手合计 |','|---|---:|---:|---:|---:|']
 mismatches=['### 直接播放抽查中的错误','', '下面列出所有可判断且手数不一致的抽查点，点击时间即可跳到对应画面。判断依据是原片中能辨认的玩家手和输出轨迹数。握持道具附近露出的指尖可能难以归属，少数标签需要人工复判。','', '| 录像 | 时间 | 原画手数 | 输出轨迹数 | 左手 | 右手 |','|---|---:|---:|---:|---|---|']
 names=['未跟踪','画面检出','弱证据','时序推算','暗部补检','光流推算','暂不显示']
 for idx,(k,label) in enumerate([('Arcade','BONEWORKS'),('Lab','Half-Life: Alyx')]):
  with (qa/(k+'-presence.csv')).open(encoding='utf-8-sig')as f:
   items=[x for x in csv.DictReader(f) if x['visual_hand_count']!='X']
   rows=[(int(x['visual_hand_count']),int(x['final_tracks']))for x in items]
   for x,(a,b) in zip(items,rows):
    if a==b:continue
    t=float(x['seconds']);minute=int(t//60)
    mismatches.append(f"| {label} | [{minute:02d} 分 {t%60:04.1f} 秒](Review.html#clip={idx}&frame={x['frame']}) | {a} | {b} | {names[int(x['left_state'])]} | {names[int(x['right_state'])]} |")
  def hit(cond):
   arr=[int(x==y)for x,y in rows if cond(x)]
   return f'{sum(arr)}/{len(arr)}'if arr else '无样本'
  lines.append('| '+label+' | '+' | '.join([hit(lambda r:r==j)for j in range(3)]+[hit(lambda r:r>0)])+' |')
 lines+=['','[主片双手握持](Review.html#clip=0&frame=2550&view=right)　·　[暗光片伸手](Review.html#clip=1&frame=4650)　·　[暗光片漏检](Review.html#clip=1&frame=2850)　·　[全程跟踪记录](Cases/Arcade/tracking.csv)','']
 page[pos:pos]=lines+mismatches+['','### 自动化复跑','',
 '从第一轮网格约束的缓存输出开始，在两个随机命名的空目录中重新计算整手避让、深度排序、单手退出过渡、八分之一帧检查和运行时导出。两条新动作流与录制使用的文件逐字节一致。复跑没有调用已选择的位移和游戏手数标签。该检查不重复 GPU 检测。见 [主片复跑](Checks/Arcade-determinism.json) 与 [暗光片复跑](Checks/Lab-determinism.json)。','',
 '另用正常桌面入口导入一段 7 秒抓握片段，独立运行识别与重定向，得到 420 帧并完成 1440p 采集和回读。该片段摘自主片，只检验入口和流程，未计为新样本。见 [桌面回归](Checks/contact-trial-Performance-sync.json)。','']
 i=next(i for i,t in enumerate(page) if '最终记录见' in t)
 ext=data(c/'reprojection_results.json')
 z=ext['observations'];fov=ext['estimatedFov'];true=ext['sourceFov']
 block=['## 把 UE 画面重新送进软件','',
 '这一项用于查找软件自身的偏差。每隔 15 秒取主片中间 3 秒的 UE 单画面，各段按 30 fps 采样，得到 12 组共 1,080 帧。每组有相同画面的无额外遮挡版和程序加遮挡版。中间用于隔开镜头的灰帧不评分。遮挡物的轨迹不读取手部位置。分别在同一组参考点上比较两次输出。','',
 '这里有真实的 UE 骨骼记录，场景和手模均由同一套工具生成。参考点要求对应手腕、指尖和至少八个关节的投影落在画内。模型内部的相互遮挡没有剔除。分母含漏检，允许时序补全。表格所列的手指全都处于第二遍新加的遮挡物内。','',
 '| 阶段 | 指尖样本 | 没有额外遮挡 | 增加遮挡 | 受遮挡后仅当帧有候选的命中 |','|---|---:|---:|---:|---:|']
 for kind,name in [('initial','基础跟踪'),('display','识别与补全'),('retarget','固定手模')]:
  p=z[kind]['extraPanel'];x=p['original'];y=p['panelTest'];n=y['eligible']
  if n:block.append(f"| {name} | {n} | {x['pct20']:.1f}% | {y['pct20']:.1f}% | {y['directHits']}/{n} |")
 block+=['',f'合成画面的实际水平视角为 {true:.1f}°，软件自动估计为 {fov:.1f}°。首次使用精简测试脚本时，相机匹配遇到退化画面，未开始手部预测。随后用正常桌面流程从相同输入重跑，没有填写相机参数。视角偏差会影响单目深度估计。未做独立视角对照，不能把误差全部归到视角上。当前检查衡量同一手模在固定背景中的自洽程度。原游戏画面仍然缺少可验证的三维关节标注。见 [抽样规则](Checks/reprojection_lock.json)、[重试原因](Checks/reprojection_retry.json)、[预测完成记录](Checks/reprojection_end.json) 和 [完整结果](Checks/reprojection_results.json)。','']
 pair=data(c/'reprojection_rigs.json')
 block+=['### 用同一手模比较新旧算法','',
 '上一表中的跟踪器和学习修正输出仍保留各自的手型、关节定义和尺度。识别与补全这一行在无额外遮挡时也只命中 1/149，说明以实录设备为目标的校准没有直接迁移到这个虚拟骨架。直接用于动画时需经过重定向。固定手模阶段统一了骨长和指尖端点，适合在本次自测里对比不同版本。','',
 '旧版读取相同的正反向基础跟踪结果和自动镜头估计。新版继续做暗部复查、手型校正和时序补全。两套固定角色的指尖骨骼定义已核对。没有用参考姿势拟合朝向、尺度或时移。','',
 '| 同组指尖 | 样本 | 旧版达标 | 新版达标 | 旧版误差中位数 | 新版误差中位数 |','|---|---:|---:|---:|---:|---:|']
 for desc,k,tag in [('画内指尖，无额外遮挡','projected','original'),('指定指尖，无遮挡物','extraPanel','original'),('同一批指尖，被遮挡物盖住','extraPanel','panelTest'),('加上手腕出画的被挡指尖','panelWithCroppedWrist','panelTest')]:
  old=pair['v6'][k][tag];cur=pair['v7'][k][tag]
  block+=[f"| {desc} | {cur['eligible']} | {old['hits']}（{old['pct20']:.1f}%） | {cur['hits']}（{cur['pct20']:.1f}%） | {old['p50mm']:.1f} mm | {cur['p50mm']:.1f} mm |"]
 block+=['','中位数只包括输出的姿势。组与组之间存在重复样本，请勿合并计数。分段结果和方向误差见[两版手模对比](Checks/reprojection_rigs.json)。','']
 page[i:i]=block
 return page