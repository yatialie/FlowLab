"""Machine-checked score tables and local provenance. Never used to change detections."""
from publish import *
import numpy as np, csv
from pathlib import Path
from collections import Counter
def read(k):return json.loads(Path(k).read_text(encoding='utf8'))
def r(x):return '—' if x is None else f'{x:.1f}'
def stamps(ids,fps):
 x0=np.unique(ids)
 if not len(x0):return '—'
 ranges=np.split(x0,np.where(np.diff(x0)>1)[0]+1)
 return '、'.join(f'{x[0]/fps:.2f} s' if len(x)==1 else f'{x[0]/fps:.2f}–{x[-1]/fps:.2f} s' for x in ranges[:8])+(' 等' if len(ranges)>8 else '')
def baseline():
 check=R/'Check';report=read(check/'Held.json');q=report['Total'];p=q['fusion'];dev=read(check/'Development.json')
 confidence=read(check/'Confidence.json')
 doc=['# 第一人称手部识别实测','',
 '## 先看未经手修的结果','',
 f"用拼拆磁力片和装订纸张两段视频开发。第一次锁定后，四段测试共 {p['totalFrames']:,} 帧，约 {p['totalFrames']/1800:.2f} 分钟。自动流程只接收 RGB 视频。四段的独立设备记录留到识别、重定向结果生成后再读取。没有逐段调镜头、摆手指、补关键帧或按动作指定接触时刻。这里的留出仅指本次流程开发，不能保证上游预训练模型从未接触过同类数据。",'',
 f"按同一帧、同一侧的手腕平移对齐，{p['validTips']:,} 个符合条件的指尖样本里，{p['tipHits20']:,} 个误差小于 20 毫米，占 **{r(p['tip20'])}%**。不做手腕对齐时，指尖三维位置误差中位数是 **{r(p['tipAbsoluteMm']['median'])} 毫米**。这个差距说明绝对深度仍不够稳定，不能用相对指尖分数证明抓住了道具。",'',
 '## 分步对照','',
 '| 输出 | 20 mm 内 | 30 mm 内 | 相对误差中位数 | 95 分位 | 腕部三维误差中位数 |',
 '|---|---:|---:|---:|---:|---:|']
 for k,name in [('base','原 FAH-S，默认焦距'),('camera','仅更换为自动估计焦距'),('ahead','FAH-L，原分辨率，正向'),('fusion','双向识别，原生关节'),('aligned','另做设备关节定义转换')]:
  x=q[k];doc.append(f"| {name} | {r(x['tip20'])}% | {r(x['tip30'])}% | {r(x['tipLocalMm']['median'])} mm | {r(x['tipLocalMm']['p95'])} mm | {r(x['wrist3Mm']['median'])} mm |")
 doc+=['',
 '原基线复用了先前 1440 像素长边、默认对角线焦距、FAH-S 视频跟踪和 MANO 拟合。新流程用多帧 VGGT-Omega 在不同中心裁切下估计水平视角，分歧过大时加入背景几何检查。换大模型这一步同时使用原分辨率、边缘跟踪设置和无网格的关节输出，无法把差额全部归于模型大小。','',
 f"主要收益来自镜头校准。加入反向镜像跟踪后，20 毫米内比例从 {q['ahead']['tip20']:.2f}% 变为 {q['fusion']['tip20']:.2f}%。指尖相对手腕的二阶位置差与参考的误差中位数从 {q['ahead']['velocityChangeMmPerFrameSq']['median']:.2f} 降到 {p['velocityChangeMmPerFrameSq']['median']:.2f} 毫米/帧²。反向通道主要帮助补检和稳定运动。", '',
 '最后一行用两段开发片的参考记录拟合了一组所有时刻、左右手共享的关节转换系数。该结果只用于对照。UE 的手指求解以原生识别轨迹为输入。转换提高了相对位置分数，双腕间距误差中位数却从 '+r(p['wristSeparationErrorMm']['median'])+' 增至 '+r(q['aligned']['wristSeparationErrorMm']['median'])+' 毫米。','',
 '## 四段留出测试','',
 '| 动作 | 时长 | 有效指尖样本 | 原基线 | 校准后 FAH-S | 新流程原生 | 转换后 | 相对误差中位数 / 95 分位 |',
 '|---|---:|---:|---:|---:|---:|---:|---:|']
 for k in BLIND:
  a=report[k];v=a['fusion']
  doc.append(f"| [{labels[k]}](Clips/{k}-Compare.mp4) | {v['totalFrames']/30:.1f} s | {v['validTips']:,} | {r(a['base']['tip20'])}% | {r(a['camera']['tip20'])}% | {r(v['tip20'])}% | {r(a['aligned']['tip20'])}% | {r(v['tipLocalMm']['median'])} / {r(v['tipLocalMm']['p95'])} mm |")
 doc+=['','百分比均按小于 20 毫米计算。所有比例使用相同参考筛选条件。片段数少且同一视频帧间相关，总比例按有效指尖数量加权，不能外推到任意游戏录像。','',
 '## 有哪些误差容易被总分掩盖','',
 f"- 参考可用的 {p['validHands']:,} 个单手帧中，{p['covered']:,} 个有同侧直接检出。按手腕距离小于图宽的 5% 统计，只有 {r(p['localizedPct'])}% 满足。因此不把有输出视为识别正确。",'',
 f"- 数据中有 {p['switchCandidates']} 个疑似左右手对调的样本。这里只统计两腕都有参考、预测位置距另一腕小于图宽 6%、且比本侧近至少图宽 5% 的情况。相互接近、离画和严重遮挡没有被这个规则完整覆盖。",'',
 f"- 以拇指和食指指尖间距不超过 30 毫米为几何上的近捏合，原生识别的精确率 {r(p['pinch']['precision'])}%，召回率 {r(p['pinch']['recall'])}%，F1 为 {r(p['pinch']['f1'])}%，原基线为 {r(q['base']['pinch']['f1'])}%。这项没有明显提升，也不能验证手与物体是否接触。",'',
 f"- 双向通道的疑点提示用于找画面跳变、遮挡和碰撞。达到复查阈值的时刻覆盖了 {sum(report[k]['reviewAudit']['flaggedWithTip30'] for k in BLIND)} 个至少有一处指尖偏差达到 30 毫米的参考帧，总共有 {sum(report[k]['reviewAudit']['framesWithTip30'] for k in BLIND)} 个这样的参考帧。持续的系统性偏差可能完全没有提示。",'',
 '| 手指 | 有效样本 | 原生 20 mm 内 | 转换后 20 mm 内 | 原生误差中位数 |',
 '|---|---:|---:|---:|---:|']
 for name,a,b in zip(['拇指','食指','中指','无名指','小指'],p['byTip'],q['aligned']['byTip']):
  doc.append(f"| {name} | {a['eligible']:,} | {r(a['within20'])}% | {r(b['within20'])}% | {r(a['mm']['median'])} mm |")
 doc+=['',f"将五根手指等权平均，原生成绩为 {r(p['macro20'])}%。主统计要求手腕在画面内、深度为正、至少八个关节可用，手腕和被评估指尖的 ARKit 置信度均不低于 0.5。缺少直接检出记为未达标，插值不计正确。误差中位数只统计有观测的样本。没有旋转、缩放拟合或时间对齐搜索。",'']
 doc+=['放宽或收紧参考置信度会改变样本构成。以原生轨迹为例，阈值为 0.25、0.50、0.75 时，小于 20 毫米的比例分别为 '+'、'.join(r(k['fusion']['tip20'])+'%' for k in confidence.values())+'。', '',
 '设备数据来自 [Apple EgoDex](https://github.com/apple-aiml-research/ml-egodex)。Vision Pro 画面由多个相机合成，设备骨架也是估计值。参考投影与 RGB 画面可能存在差异。以上数字反映与设备的一致性。','',
 '## 文件和复核','',
 '第一轮的代码摘要见 [识别锁定记录](Checks/locked.json) 和 [重定向锁定记录](Checks/geometry.json)。每段的原始推理结果、导出时刻和文件校验值保存在 Checks/FirstPass。后续的边缘排重和表面避让独立保存。','',
 '查看 [分步统计](Checks/Held.csv)、[逐指统计](Checks/Held.json)、[参考置信度敏感性](Checks/Confidence.json)、[额外测试记录](Checks/challenge.json)、[受控丢帧测试](Checks/TemporalTests.json)。']
 return doc

def additional():
 q=read(R/'Check/ChallengeMetrics.json')
 v=q['fusion']
 return ['','## 通用修复和新增实录','',
 '浏览留出片时发现了局部重影和穿插，随后才增加边缘重复轨迹排除和帧间表面检查。原始留出分数保留在上文，第二轮只用来做回归对照。新规则根据视野边界、两腕可见性、轨迹在邻近时刻的持续性、两手形状及间距决定是否排除重复检测。它在整理桌面中排除了 21 个重复候选，这些帧原本不在参考评分范围内。四段原生成绩不变。','',
 '在第二轮代码和权重固定后，再输入一段此前未使用的 [卡片装拆](Clips/Cases-Compare.mp4)。片长 59.63 秒，1,789 帧。两手全部直接检出。使用相同的误差定义，独立结果如下。','',
 '| 输出 | 20 mm 内 | 30 mm 内 | 中位数 | 95 分位 |',
 '|---|---:|---:|---:|---:|']+[f"| {s} | {r(q[k]['tip20'])}% | {r(q[k]['tip30'])}% | {r(q[k]['tipLocalMm']['median'])} mm | {r(q[k]['tipLocalMm']['p95'])} mm |" for k,s in [('base','原 FAH-S'),('camera','只校准相机'),('ahead','正向 FAH-L'),('fusion','双向识别'),('aligned','设备关节转换')]]+['',
 f"该段有效指尖样本 {v['validTips']:,} 个。大模型和双向融合在这段的 20 毫米达标率都低于只校准镜头的小模型。这个反例也保留在 [完整指标](Checks/ChallengeMetrics.json) 中。",'',
 '另一段 [钩针近景](Clips/Crochet-Compare.mp4) 直接通过识别入口输入原始 WebM 文件，仍使用相同的重定向处理。原视频经时间戳核对后定为 30000/1001 fps，逐帧同步的是转码后的版本。它来自独立来源，且 FAH 上游曾展示过该素材。它没有设备参考，只用于流程压力测试，未合并到上面的分数中。']
def skin(keys):
 table=['','## 网格和画面检查','',
 '每只手共 33 根驱动骨，其中 16 根辅助骨使用相邻旋转的中间值。一套静态权重由合成姿势优化，所有视频共用。对指尖、关节活动范围、手指厚度和虎口空隙作统一约束，再对时间连续的交叠做有界修正。没有读取动作类别或逐段设置时间点。','',
 '| 动作 | 第一轮交叠帧 | 新版整帧交叠 | 新版帧间采样交叠 | 表面避让最大位移 | 原始／新版较大伸缩 |',
 '|---|---:|---:|---:|---:|---:|']
 for name in keys:
  a=read(OUT/'Cases'/name/'summary.json')
  pre=OUT/'Checks/FirstPass'/name/'summary.json'
  file=OUT/'Checks'/(name+'-strain.json')
  strain='未测'
  if file.exists():
   q=read(file);frac=lambda w:100*(w['collapsedFraction']+w['stretchedFraction'])
   strain=f"{frac(q['direct']):.1f}% / {frac(q['elastic']):.1f}%"
  inter=sum(x['hitFrames'] for x in a['between'] if x['offset']>0)
  table.append(f"| {labels[name]} | {read(pre)['intersections'] if pre.exists() else '—'} | {a['intersections']} | {inter} | {a['maxCorrectionMm']:.1f} mm | {strain} |")
 table+=['','整帧碰撞在重建的蒙皮三角面上检查。帧间按相邻局部四元数插值，每帧间隔检查 25%、50%、75% 三个时刻，不跨剪辑点。分区覆盖不同手指、指甲、指和掌腕以及两手间的几何，指缝连接面部分只做手间测试。不包括衣袖、同一指内部、所有皮肤褶皱或手与实物接触。零计数仅表示在这些样本和分区未检出。','',
 '较大伸缩按同一姿势、相同一批关节附近网格边计算。每七帧取一次，每只可用的手取最多 2,700 条边，与静止网格相比偏长或偏短超过 28% 的次数占比。该比值不能解释为手指识别错误率。','',
 '### 可以直接复查的时刻','']
 for k in keys:
  d=OUT/'Checks'/(k+'-between.json')
  if d.exists():
   m=read(d);f=read(OUT/'Cases'/k/'summary.json')['fps']
   times=sorted(set(a[0] for a in m['intersections']))
   if times:table.append(f"- [{labels[k]}](Clips/{k}-Compare.mp4) 还有交叠，相关采样从 {stamps(times,f)} 开始。")
 table+=['- [整理桌面](Clips/Desk-Compare.mp4) 在 47 秒附近只有部分手指入画，适合检查边缘重复轨迹。','- [装订纸张](Clips/Staple-Compare.mp4) 在 17 到 20 秒双手接近，适合对照拇指相对位置。','- [编绳](Clips/Braid-Compare.mp4) 在 54 到 56 秒两手靠近细绳，能看出手指位置估计和物体接触的区别。','',
 '### 画面与导出核对','',
 '对比片每个时间点由左侧视频帧和右侧 UE 5.9 独立游戏视口一次编码合成。录制使用固定时间步长和离屏游戏视口，原始 UE 画面为 2560 × 1440，左右对比各 1920 × 1080，另加 120 像素标题栏。帧率表示时间采样，不代表电脑实时运行帧率。无音轨。','',
 '| 片段 | 源帧数 | UE 骨骼回读帧 | 黑帧 | 快动作同帧最接近 | FBX 位置最大差 |',
 '|---|---:|---:|---:|---:|---:|']
 for k in keys:
  syn=read(OUT/'Checks'/(k+'-sync.json'));render=read(OUT/'Checks'/(k+'-proof.json'))
  path=OUT/'Checks'/(k+'-viewport.json');win='未测'
  if path.exists():
   scene=read(path);win=f"{scene['baseWins']}/{scene['fast']}"
  p=OUT/'Checks'/(k+'-blender.json')
  bx=f"{read(p)['maxMm']:.4f} mm" if p.exists() else '未测'
  table.append(f"| {labels[k]} | {syn['total']} | {render['pose']['frames']} | {syn['blackFrames']} | {win} | {bx} |")
 table+=['','逐帧比对游戏读回的 66 根骨骼与待播轨迹，再完整解码成片，检查帧数和两侧缩略图亮度偏差。钩针片的快速动作轮廓核对使用解码后的独立 UE 片，其余使用录制的原始视口帧。快速动作抽查使用肤色区域及模型投影近似轮廓，比对同一帧和前后各两帧的交并比。这一项只检查播放同步。每个 Blender 文件重开后抽查最多 31 个时刻，对比零时间偏移导入的 FBX。29.97 fps 的 FBX 在 Blender 4.5.17 中另外按时间基准校正关键帧读取位置，操作已放入 OpenFBX.cmd。']
 return table
def allfiles(keys):
 labels.update(Cases='卡片装拆',Crochet='钩针近景')
 for name in keys:
  for ext in ['-blender.json']:
   p=R/'Check'/(name+ext)
   if p.exists():copy(p,OUT/'Checks'/p.name)
 for file in ['locked.json','geometry.json','challenge.json','Development.json','Development.csv','Held.csv','Held.json','Confidence.json','Guarded.json','Recovery.json','TemporalTests.json','ChallengeMetrics.json']:
  copy(R/'Check'/file,OUT/'Checks'/file)
 for key in BLIND:
  copy(R/'Check'/(key+'-reference.npz'),OUT/'Checks'/(key+'-reference.npz'))
 thirds=read(R/'Check/thirds.json')
 temporal=['','## 长片中的变化','',
 '每条视频按帧数分成三等份。各段只统计有设备参考且检出的指尖，单位为毫米，口径为原生轨迹相对手腕的误差中位数。动作、遮挡和参考覆盖率也在变化，仅凭前后差值不能断定长时间积分漂移。','',
 '| 片段 | 前段 | 中段 | 后段 |','|---|---:|---:|---:|']
 for k in BLIND+['Cases']:
  temporal.append('| '+labels[k]+' | '+' | '.join(str(z[0]) for z in thirds[k])+' |')
 temporal+=['','[每 10 秒统计](Checks/TimeBlocks.csv) 保留各段的有效样本量。审片页的“设备事后核对”来自对应的逐帧记录，只用于回看。它不会反馈给识别器或重定向。']
 edge=read(OUT/'Cases/Crochet/summary.json')
 misses=['','## 失败样本也保留在原始时间线上','',
 '- [多米诺](Clips/Domino-Compare.mp4) 第 1,266 帧，左手实际已出画，软件仍产生了左手候选。第 2,395 帧附近的右手也只露出一小部分。这两处都触发了低置信度提示。','',
 f"- [钩针近景](Clips/Crochet-Compare.mp4) 有 98.2% 的已检出手帧将手腕估在画外，手模指尖相对图像跟踪的偏差中位数达到 {edge['fingerToImageHeadPx']['median']:.1f} 像素。第 824 帧的左手拇指与握法明显不符。右手过早出现的候选、手指交叠和近景材质问题都保留在内。该片不适合直接用于角色动画。这里测量的是两个软件输出间的分歧，不是与真人真值的误差。",'',
 '- 姿势准确、指尖接近和握紧道具是不同问题。同步片仅证明同一输入帧对应同一段 UE 手部动作。可见手模没有拿着原片中的道具。']
 doc=baseline()+additional()+temporal+misses+skin(keys)
 doc+=['','实际还从交付目录启动过独立程序，以正常游戏计时播放完 59.63 秒的卡片动作。摘录见 [实机运行记录](Checks/LivePlayback.txt)。[加速切换测试](Checks/Playlist.txt) 检查了八个动作的加载和播完事件。另有 [重复运行对照](Checks/Retry.json)。本次在同一台电脑上测试，未做跨电脑性能验收。']
 (OUT/'测试记录.md').write_text('\n'.join(doc)+'\n',encoding='utf8')
 print('REPORT',len(doc))
if __name__=='__main__':allfiles(sys.argv[1:])
