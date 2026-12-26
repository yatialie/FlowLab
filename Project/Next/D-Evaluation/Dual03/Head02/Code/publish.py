"""Offline research report. Measurements are read from locked post-fit tables."""
from judge import *
from jinja2 import Environment,FileSystemLoader,StrictUndefined
from types import SimpleNamespace as Row
results=load(E/'spatial.json')
total=load(E/'summary.json')
primary=['Room','Other','Fast']
labels={'Room':'书架 · 左后方','Front':'书架 · 左前方','Side':'书架 · 近侧面','Dim':'低照度 · 左后方','Bare':'空房 · 左后方','Other':'不同视野 · 左后方','Fast':'快速转头 · 左后方'}
names={'Room':'步枪换弹','Other':'手枪换弹','Fast':'快速转头'}
modes={'Solo':'独立单机，预设 90°','A':'只用 A 手部，共用自估焦距','B':'只用 B 手部，共用自估焦距','Static':'双机，沿用首帧关系','Dynamic':'双机，视频全自动','Known':'双机，额外给一次机距'}
def perc(q):return f"{100*q['hits']/q['n']:.1f}%"
def m(q,key,stat='median'):return f'{q[key][stat]:.2f}' if key in q else '—'
def fov(x):return ' / '.join(f'{y:.2f}°'for y in x) if x else '—'
def make(k):
 q=results[k]
 return Row(name=labels[k],count=f"{q['valid']} / {q['frames']}",angle=m(q,'rotation'),direction=m(q,'direction'),fov=fov(q.get('fov')),true=fov(q['fovUE']),cls='pick' if k in primary else '')
def metric(k):
 q=results[k];return Row(label=names[k],baseline=f"{q['scalePrior']:.1f} / {q['actualBaseline']['median']:.1f}",auto=m(q,'automaticProbe'),extra=m(q,'oracleProbe'),p90=m(q,'oracleProbe','p90'))
def widget():
 z=np.load(J/'Room/blind.npz');v=z['h'][0];pts=z['xyz']
 pt=pts[np.argmax((pts[:,2]>1)&(pts[:,2]<6))]
 q=v[:3,:3].T@(pt-v[:3,3])
 s=results['Room']['scalePrior']
 return dict(x=float(q[0]),y=float(q[1]),z=float(q[2]),f=float(z['focal'][0]),baseline=float(norm(v[:3,3])*s),depth=float(norm(pt)*s))
def web(h,ctrl):
 gallery=[
 dict(key='Room',label='左后方',desc='132 / 132 帧定位。两机都看见了同一片书架、桌面与箱体，可以用静止物体建立共同坐标。'),
 dict(key='Side',label='近侧面',desc='113 / 132 帧定位。即使有一部分共同背景，估计出的机间方向仍偏了 5.64°（中位数）。'),
 dict(key='Front',label='左前方',desc='0 / 132 帧定位。两机都拍到手和道具，身后与身前却是不同的书架。'),
 dict(key='Dim',label='低照度',desc='45 / 132 帧定位。同一个布局，光线不足时大部分书脊无法稳定匹配。'),
 dict(key='Bare',label='空房间',desc='0 / 132 帧定位。手与道具在动，空墙上没有足够的静止特征。')]
 rows=[];known=sum(ctrl[k]['hits']for k in primary[:2])
 for key,label in modes.items():
  if key=='Known':
   hits=[ctrl[k]['hits']for k in primary];occ=sum(ctrl[k]['occ']for k in primary[:2])
  else:
   hits=[h[k][key]['hits']for k in primary];occ=h['actions'][key]['groups']['occ']['after']
  s=sum(hits[:2])
  rows.append(Row(name=label,cls='pick' if key=='Dynamic' else '',rifle=hits[0],pistol=hits[1],turn=hits[2],occ=occ,total=f"{s:,} · {s/25.2:.1f}%"))
 d=h['actions']['Dynamic'];g=d['groups']['all'];pair=h['actions']['paired']['A']
 k=min(primary[:2],key=lambda name:h[name]['examples']['loss'][1])
 frame,lost=h[k]['examples']['loss'];idx=frame+(132 if k=='Other' else 0)
 context=dict(gallery=gallery,scenes=[make(k)for k in ('Room','Other','Fast','Side','Front','Dim','Bare')],metric=[metric(k)for k in primary],hands=rows,ah=perc(h['actions']['A']),dh=perc(d),kh=f'{known/25.2:.1f}%',gain=g['gain'],loss=g['loss'],shared=pair['common'],aw=m(pair,'beforeMm'),dw=m(pair,'afterMm'),lossFrame=idx,lossLabel=f"{names[k]}第 {frame} 帧，双机比相同焦距下只用主机少 {abs(lost)} 个达标指尖。",probe=widget())
 env=Environment(loader=FileSystemLoader(S),undefined=StrictUndefined,autoescape=True)
 (D/'Review.html').write_text('\n'.join(env.get_template(s).render(**context)for s in ['review.html','end.html']),encoding='utf8')
def report(h,ctrl):
 yield """# Head02 · 只用两段视频的无标记动态空间标定

FlowLab 0.2 研究 · Dual03 · 2026-12-22 · UE 5.9 独立游戏进程

[交互审片](Review.html) · [定位演示](Clips/Spatial.mp4) · [4K 手部对照](Clips/Hands.mp4) · [逐帧空间记录](Checks/camera.csv) · [逐手记录](Checks/hand-frames.csv)

**结论**　静止背景重叠充分、有多个深度层次时，两路 RGB 可自动恢复焦距、相对朝向、无绝对尺度的平移轨迹和短片整帧时间差。普通透视图像不能唯一确定物理尺度。本次依靠预训练手部模型推算真实距离，三个主测试的距离均偏短。有效 472 帧的操作区误差中位数 101.04 mm。不能据此交付可靠的厘米级自动标定。若用户坚持只给两段视频，建议只使用通过检查的相对位姿，尺度不可靠时保留主机结果。

## 1　输入与方法

独立工程移除了参考网格、墙面标记和头戴标记，仅保留无图案的摄像机外壳。房间内是普通书柜、文件盒、书、桌椅和灯具的几何模型。空房只保留墙面、顶地与人物道具。求解不读房间坐标、物品尺寸、人体真值、头戴结构、相机位姿、UE 视野、IMU、深度、校准照片或声音。主副机为同一表演的独立渲染，4K、60 帧/秒、无畸变针孔模型。分次采集后逐帧比对双路骨骼相同。上一轮双面码初始化和检测均未使用。

- 固定副机使用抽样时间中值背景和亮度稳定掩膜。把两片缩到 1920 × 1080，在 A 每隔 8 帧找一次 RootSIFT 互选匹配，用 MAGSAC 过滤并检查单平面以外的特征数量，再用双向金字塔光流延长轨迹。没有人工点选或逐帧修正。
- 以两台各自固定的焦距、中心主点、方形像素为假设。多帧基础矩阵约束两台相机的焦距，选择视差和覆盖较好的帧初始化三维点。B 固定为坐标原点，联合优化两台镜头焦距、A 关键帧位姿与三维点。逐帧 PnP 和非线性细化后要求内点至少 15 个、内点比例至少 30%、覆盖至少 4% 画面、中位像素残差不大于 2 px。尺度先按有效帧机距中位数归一化。
- 在三段主测试上用估出的镜头参数分别运行 FAH，长边 1920，正向和反向识别。对同侧手的关节视线，在 ±10 帧里找最符合极线约束的时间差。主机与固定副机各自估计的腕和四个掌指关节三维点之差，投到两镜头中心连线上，筛掉低证据点后取中位数得到统一比例。该比例来自训练模型的单目深度先验，不使用 UE 手长校正。绑定到目标手模只在相机解算结束后发生。
- 相机融合方案均是离线全段处理。真实相机的畸变、电子防抖、滚动快门、运动模糊、可变帧率、长时钟漂移和实拍人体外观未模拟。已知固定副机身份，程序不负责从两段任意录像里确认是否同次表演。

方法依据可查 [OpenCV 两视图位姿分解](https://docs.opencv.org/4.13.0/d9/d0c/group__calib3d.html)、[Structure-from-Motion Revisited](https://openaccess.thecvf.com/content_cvpr_2016/papers/Schonberger_Structure-From-Motion_Revisited_CVPR_2016_paper.pdf) 和 [COLMAP 相机参数说明](https://github.com/colmap/colmap/blob/main/doc/faq.rst)。本次程序为本地 OpenCV、SciPy 实现，数值全部来自本机实验。

## 2　七组几何试验

普通换弹取步枪 132 帧、手枪 120 帧，压力段 228 帧复用步枪动作往返播放并大幅转头。只有这三组进入主要定位和手部评分。其余四组用步枪相同动作做可用性检查，未完成手部还原。低照度复用同场景较暗的首轮试拍。视野与姿态真值在求解完成后由独立评分程序读取。

| 条件 | 有效帧 | 自估 A / B | UE 真值 | 旋转中位 / P90 ° | 基线方向中位 ° | 归一化位置误差 % | 给一次机距后操作区中位 mm |
|---|---:|---:|---:|---:|---:|---:|---:|"""
 for k in ['Room','Other','Fast','Side','Front','Dim','Bare']:
  z=results[k];r=make(k)
  yield f"| {r.name} | {r.count} | {r.fov} | {r.true} | {r.angle} / {m(z,'rotation','p90')} | {r.direction} | {m(z,'normalizedPercent')} | {m(z,'oracleProbe')} |"
 yield """
归一化误差为各自除以有效段机距中位数后，两个主机光心位置向量之差的长度，按百分比报告。角度和距离只统计输出帧，缺失保留总数。左后方副机在 A 初始左 52、后 20、上 14 cm，近侧面在左 72、前 28、上 9 cm，左前方在左 50、前 100、同高。均为试验布置，无通用最佳角度结论。近侧面虽然输出较多，却有显著方向偏差。快速转头第 197–204 帧失败，205 帧恢复。左前方与空房没有通过共同建图检查，不能由此断言所有无标记算法都必然失败。

## 3　两段视频能否自动恢复厘米

透视投影只看到空间坐标的比值。将点云和每帧相机平移同时乘以 0.5、1.8、2，所有有效帧正深度点的重投影最大改变量小于 0.000001 px。消除这个共同倍数需要尺度信息，借助学习先验只能给近似值。

| 测试 | 机距估计 / 真值中位 cm | 偏差 | 视频估距操作区中位 / P90 mm | 额外给一次机距中位 / P90 mm |
|---|---:|---:|---:|---:|"""
 for k in primary:
  z=results[k];x=metric(k)
  yield f"| {x.label} | {x.baseline} | {z['baselineBiasPercent']:.1f}% | {x.auto} / {m(z,'automaticProbe','p90')} | {x.extra} / {x.p90} |"
 yield """
操作区取 A 镜头前 50 cm 的中心和上下左右各偏 10 cm 的五个点，逐帧计算在固定 B 坐标下的三维均方根误差。真实首个有效帧间距对照只缩放整段轨迹，未对齐角度、平移方向或时间。首帧机距为 57.45 cm，仅在评分和单独的额外距离试验使用。各组有效帧共 472 / 480。纯视频操作区误差中位 101.04、P90 127.77、峰值 142.33 mm，低于 10 mm 为 0 / 480。增加一次真实机距后依次为 3.97、5.78、41.45 mm，低于 10 mm 为 465 / 480。多量 2% 时中位数 11.88 mm，少量 2% 时 12.95 mm。上述一次尺度是理想对照，实机测量光心间距的准确度未验证。

三段原片自动选择的时间差为 0 帧。将检测序列注入 0、±1、±2、±4 帧偏移，共 21 次均找回，残差中位、P90、峰值为 0 个整帧。只有 3 段，不能给出亚帧精度。用手枪和步枪的检测互换测错片，残差比分别匹配时更大。转头段复用同一条步枪动作，与步枪片段误配时也通过了时间一致性分数，重复动作仍有风险。见 [空间分项](Checks/spatial.json) 和 [时间与尺度敏感性](Checks/summary.json)。

## 4　手部还原

每段先用独立单路 90° 预设做无副机对照。共用自估镜头的 A、B 分别只用单边手部观测，镜头参数来自双片静态背景。B 独立求解后用自动估计的相机关系变换到 A 坐标评分。静态组与动态组使用同一批观测和同一估计比例，前者沿用首帧位姿。两条动态路线都在缺失帧退回同焦距 A。共用 240 步手部求解器与同一目标手模。按 UE 游戏进程 A 局部视角回放并回读，不把道具、参考姿势或人工编辑作为输入。

同侧同帧同指分别扣自身腕平移，三维误差严格小于 20 mm 计达标。出画和漏失计失败。指尖由末节方向和静态手模长度估算。受挡用实际移动主机画内且道具射线命中的样本，未检查身体和手指互挡。状态为当帧候选 / 仅推算 / 缺失，腕与屈伸只计各方案有效手帧。

| 组别 | 方案 | 指尖达标 | 受挡达标 | 腕中位 / P90 mm | 屈伸 MAE ° | 状态 | 十指同时达标 |
|---|---|---:|---:|---:|---:|---:|---:|"""
 for k in ['Room','Other','actions','Fast']:
  for method,label in list(modes.items())[:-1]:
   z=h[k][method];o=z['groups']['occ']
   yield f"| {names.get(k,'两条换弹')} | {label} | {z['hits']} / {z['n']} · {perc(z)} | {o['after']} / {o['n']} | {m(z,'wristMm')} / {m(z,'wristMm','p90')} | {z['angle']:.2f} | {' / '.join(map(str,z['states']))} | {z['all10']} |"
 p=h['actions']['paired']['A'];d=h['actions']['Dynamic'];g=d['groups']
 yield f"""
两条换弹 A 与动态双机共有 {p['common']} 个有效手帧，腕中位 {m(p,'beforeMm')} → {m(p,'afterMm')} mm，屈伸 {p['beforeFlex']:.2f}° → {p['afterFlex']:.2f}°。全片新增 {g['all']['gain']} 个达标，丢失 {g['all']['loss']} 个。受挡组新增 {g['occ']['gain']} 个、丢失 {g['occ']['loss']} 个。原主机画内未被道具遮挡组新增 {g['clear']['gain']} 个、丢失 {g['clear']['loss']} 个。主机出画组新增 {g['outside']['gain']} 个、丢失 {g['outside']['loss']} 个。压力段第 197–204 帧完整回退到同焦距 A，保留失败与无输出。

独立的额外距离对照仅做 CPU 重算，不在四格片中。分别给首次机距后，步枪、手枪与转头的指尖命中为 {ctrl['Room']['hits']} / 1320、{ctrl['Other']['hits']} / 1200、{ctrl['Fast']['hits']} / 2280。两条换弹合计 {(ctrl['Room']['hits']+ctrl['Other']['hits'])/25.2:.1f}%。尺度以外的遮挡、候选错误和手指朝向仍需解决。见 [逐指统计](Checks/hands.json) 与 [逐手数据](Checks/hand-frames.csv)。

## 5　建议

只给视频时，先检查两机能否持续共同拍到有景深的静止背景，再自动估镜头、相对运动和时间差。绝对尺度只能显示为估计，缺乏可信依据时保留单机，避免默认强制融合。若允许引入一次物理长度，可以在一个明确时刻量两机光心距离，不必在房间或相机上贴码。仍需在独立真实素材验证估距、运动模糊、漂移和不同人物的手型。没有更改桌面版、其他游戏或原有标记版结果。

[实验代码](../../Project/Next/D-Evaluation/Dual03/Head02/Code/) · [本机独立工程](../../Hands/LensLab_Head02/Stage/NightShift.uproject)
"""
if __name__=='__main__':
 h=load(E/'hands.json');ctrl={k:load(E/(k+'-distance-only.json'))for k in primary}
 web(h,ctrl)
 text='\n'.join(report(h,ctrl))
 (D/'Report.md').write_text(text,encoding='utf8')
 for target in ('Review.html','Clips/','Checks/'):
  text=text.replace(']('+target,'](../../../../../Deliveries/NightShift-Head02/'+target)
 text=text.replace('](../../Project/Next/D-Evaluation/Dual03/Head02/Code/','](Code/').replace('](../../Hands/','](../../../../../Hands/')
 (S.parent/'Report.md').write_text(text,encoding='utf8')

