"""Create an auditable report directly from the two UE readback tracks and the two controls."""
from lab import *
import csv
def report():
 data=load(E/'Rebound.json');base=load(E/'Results.json');mask=load(E/'ItemTest.json')['rows']
 info=data['views'];details=data['shots']
 pair=lambda a,b:f"{a}/{b}（{a/b*100:.1f}%）"
 lines=['# 单机位换弹动捕　90°、110°、130°','',
 '[逐帧审片](Review.html)　·　[统一到 90° 游戏回放](Clips/GameView.mp4)　·　[道具遮挡对照](Clips/ItemTest.mp4)　·　[逐手逐帧表](Checks/rebound-per-hand.csv)','',
 '建议先试水平 110°，镜头向下约 30°。先拍一次完整的取物、交接和复位。如果手会出画，改试 130°。若手已经完整入画，优先调整道具与手指的相对位置，保留真实发力和抓握。手指细节仍应单独核查。','',
 '这两个动作里，130° 的手部入画最完整，但手腕深度误差更大。拿掉道具后，110° 下的指尖精度改善明显。仍有手指弯曲不对、两手交叠和握姿偏松，未达到可直接用于精细接触动画的程度。只有两条 UE 模板动作，不能把这组数字直接套用到真人。','',
 '![三档视野在同一 90 度镜头的对照](Preview.jpg)','',
 '## 录制与还原','',
 '三档都固定同一相机位置及方向，各自拍摄步枪换弹 132 帧和手枪换弹 120 帧。每档有 252 帧、504 个单手帧、2,520 个指尖样本。表格先合并样本，再计算比例与误差。','',
 '| 水平视野 | 双手完整入画 | 有标记出画的帧数 | 手腕误差中位数 | 屈伸角平均绝对误差 | 指尖达标率 |','|---|---:|---:|---:|---:|---:|']
 for f,m in info.items():
  tips=m['allTips']
  lines.append(f"| {f}° | {pair(m['allInside'],252)} | {252-m['allInside']} | {m['wristMm']['median']:.1f} mm | {m['hingeDeg']['mean']:.1f}° | {pair(tips['hits'],tips['n'])} |")
 lines+=['','完整入画要求左右手全部 42 个标记点投影在画幅内，含虚拟指尖。道具、手臂和另一只手仍可能挡住标记点。录制角度不影响原始 3D 骨骼，镜头越广，手在像素中越小。','',
 '指尖达标的条件是同帧同侧同指相对于各自手腕的三维位置误差小于 20 毫米。十指全部计入，出画也计入，缺失计未达标。只扣除两只手腕本身的平移，不做姿势对齐、时间平移或逐帧缩放。该指标衡量手型及手掌朝向，手腕漂移要另看。','',
 '### 画面检出、推算与漏检','',
 '这里把手腕在画内且至少有 11 个标记点入画的手定义为可评估手。每只手每一帧单独计一次。这是几何标准，不能证明每个手指都可见。画面检出是指这个时刻存在通过筛选的同侧图像候选，但仍可能有单指估错。','',
 '| 视野 | 可评估手 | 当帧无检出 | 经推算仍无输出 | 有输出且腕位置落在画面对角线 6% 内 | 全片推算手帧 / 有轨迹手帧 |','|---|---:|---:|---:|---:|---:|']
 for f,m in info.items():
  n=m['inside']
  lines.append(f"| {f}° | {n} | {pair(m['observedMiss'],n)} | {pair(m['miss'],n)} | {pair(m['withinScreenRadius'],n)} | {pair(m['inferred'],m['tracked'])} |")
 lines+=['','### 比较相同的手和时刻','',
 '三档共用同一批完全入画、均有输出的 429 个单手帧。手部像素跨度用 21 个投影点最小水平包围框的对角线计算，取中位数。该批次里的指尖达标率相近。全片指标提高的一部分来自广角覆盖了更多姿势。','',
 '| 视野 | 原片手部跨度 | 腕误差中位数 | 同一批指尖达标 | 同一批屈伸误差 | 全片局部旋转误差均值 | 关节绝对位置误差中位数 |','|---|---:|---:|---:|---:|---:|---:|']
 for f,m in info.items():
  a=m['sharedTips']
  lines.append(f"| {f}° | {m['sharedSpan']['median']:.0f} px | {m['sharedWrist']['median']:.1f} mm | {pair(a['hits'],a['n'])} | {m['sharedHinge']['mean']:.1f}° | {m['localRotationDeg']['mean']:.1f}° | {m['jointWorldMm']['median']:.1f} mm |")
 lines+=['','屈伸角按每指相邻三段方向计算两处夹角差，包含拇指。全片局部旋转比较 15 个指节相对于上一级骨骼的旋转差，每指第一节以手掌为参考，包含轴向扭转。最后两列按本档所有有输出的手统计。关节误差直接比较手腕和每指三个原始骨骼中心的相机坐标，不含虚拟指尖。','',
 '### 分动作结果','',
 '| 录制 | 步枪完整入画 | 步枪指尖达标 | 手枪完整入画 | 手枪指尖达标 |','|---|---:|---:|---:|---:|']
 for f in info:
  r,p=[details[k+f]for k in MOVES]
  lines.append(f"| {f}° | {r['allInside']}/132 | [{r['allTips']['hitPct']:.1f}%](Clips/Rifle{f}-Same.mp4) | {p['allInside']}/120 | [{p['allTips']['hitPct']:.1f}%](Clips/Pistol{f}-Same.mp4) |")
 lines+=['','步枪换弹中，左手伸向侧下方，130° 的全片指尖达标率最高。手枪换弹中，90° 的指尖达标率略高。每档只有两次动作，连续帧关联很强，不宜从小差别推断通用最优设置。','',
 '## 保持 110°，只改变道具是否出现在画面中','',
 '这是在主测试后增加的独立对照组。逐字节核对，两次原始骨骼读回数据完全相同。枪体、它的投影和阴影会随道具一起消失。隐藏道具的录像仍保持原来的握姿。该实验帮助判断当前视角下的遮挡影响，不能保证真人空手模仿时抓握姿势也不变。','',
 '![相同换弹动作有无道具对照](Control.jpg)','',
 '| 比较范围 | 有道具 | 隐藏道具 |','|---|---:|---:|']
 for name,k,field in [('步枪全部指尖','Rifle','everyTip'),('手枪全部指尖','Pistol','everyTip'),('两组全部指尖','Both','everyTip'),('原来被道具挡住的画内指尖','Both','originallyBlocked'),('原来被道具挡住且两版均有轨迹','Both','originallyBlockedShared'),('原来射线未碰到道具的画内指尖','Both','originallyClear')]:
  x,y=[mask[k][q][field]for q in ('normal','Bare')]
  lines.append(f"| {name} | {pair(x['hits'],x['n'])} | {pair(y['hits'],y['n'])} |")
 lines+=['','遮挡判定沿原始相机到原手骨末端标记的射线，检查是否至少提前 2 毫米碰到道具的三角网格。只统计道具，手指相互遮挡未单独标注。遮挡分组本身也受姿势难度影响。隐藏道具对照可以在同一批点上做成对复核。','',
 '## 如何复查','',
 '- [交互审片](Review.html) 可切换动作，按 1、2、3 改变录制视野并保留当前帧。K 切换标记，空格播放，方向键逐帧。画面右侧没有注入原道具或原手势。','- [步枪出画时刻](Review.html#take=Rifle&f=90&i=36) 可切换 130°。另看 [手枪左手回落](Review.html#take=Pistol&f=110&i=37) 和 [右手食指握持](Review.html#take=Rifle&f=110&i=18)。',
 '- [四格主片](Clips/GameView.mp4) 左上为 90° 原动作，其余三格为各自录制后再用相同的 90° 游戏视角从引擎输出。21 秒主片含 30 fps 原速与四分之一速。慢放逐帧保留全部采样。原速高帧率版本见 [步枪](Clips/Rifle-Game90.mp4) 和 [手枪](Clips/Pistol-Game90.mp4)。均无声。','- [遮挡对照](Clips/ItemTest.mp4) 上排有道具，下排隐藏道具，左右是原动作与对应反推。四分之一速。','- [本机 UE 反推回放](02_UE.cmd) 和 [原始动作回放](03_UE-Source.cmd) 使用本机 UE 5.9 游戏模式，默认显示 110° 反推结果与 90° 原片，播放视野均为 90°。空格暂停，左右方向键逐帧，R 重播，Esc 退出。独立地图为 /Game/Watch/L_Ego。','',
 '## 数据说明与限制','',
 '原片使用本机 UE 5.9 模板 MM_Rifle_Reload 和 MM_Pistol_Reload，从单一头部机位输出，使用 SKM_Manny_Simple 与同一套手部材质。没有复刻游戏场景。手和手指由原动作驱动，静态枪模绑定 weapon_r。模板未提供本次可直接配套的弹匣分离轨迹，因此不评价弹匣、枪械运动或接触力。','',
 '源相机固定在骨架空间（−6，2，166）厘米，偏航 102°，俯角 30°。画幅 16:9，水平视野 90°、110°、130°，透视无畸变。相机在 UE 中统一到原点，通过刚体变换将原骨架变换到该视图。每条 3840 × 2160、60 fps。两条分别覆盖 2.2 秒和 2.0 秒，不重复尾帧。','',
 'AutoHands 8.2 近景预览版按同一配置独立运行。每次输入一段 RGB 录像和对应的已知水平视野。4K 是录制分辨率，主识别长边为 1920，补检另有缩放。原姿势文件、道具轨迹、其他视角、评分表未传给识别器。没有按手调姿势，所有帧都计入评分。','',
 '模板手没有指尖末端骨。手腕及每指三节为真实 UE 关节。指尖按末节骨骼朝向和静止网格估算，长度取该末节权重大于 0.51 的顶点到骨骼起点距离的第 98 百分位，两边使用一致的末端定义。隐藏的手计为漏失，不参与有输出样本的毫米及角度汇总。','',
 '软件默认先重定向到 AutoHands 手臂。额外同骨架复核只使用其 UE 回读出的手腕、手掌方向、各指节方向及原手模的静止尺寸，未使用原动画的逐帧姿势。手臂外观、前臂方向和手背扭转是估计，画面个别时刻有交叠。原生 AutoHands 手模与同骨架结果分别保存，后者是主表的比较对象。','',
 '| 视野 | AutoHands 手模指尖达标 | 同骨架指尖达标 | 软件手模网格交叠帧（步枪 / 手枪） |','|---|---:|---:|---:|']
 for f,m in info.items():
  n=[load(D/'Cases'/(k+f)/'summary.json')['between'][0]['hitFrames'] for k in MOVES]
  lines.append(f"| {f}° | {base['views'][f]['allTips']['hitPct']:.1f}% | {m['allTips']['hitPct']:.1f}% | {n[0]} / {n[1]} |")
 lines+=['','网格交叠按软件手模的整数帧几何检测统计，不能外推为同骨架或道具接触准确度。两个模型的姿势与标记定义、手掌尺寸都可能不同。原手模和同骨架分数差不能全部归因于尺寸。','',
 '## 文件与复现','',
 '[原测试方案](Checks/plan.json)　·　[同骨架原始统计](Checks/Rebound.json)　·　[软件原生统计](Checks/Results.json)　·　[遮挡实验](Checks/ItemTest.json)　·　[验收记录](Checks/Release.json)　·　[本机实验代码](LensLab-Scripts.zip)','',
 r'实验目录 C:\FlowLab\Hands\LensLab，工程 Stage\NightShift.uproject。识别器仍使用旁边的 AutoHands8 目录和本机已有权重。脚本压缩包为本机实验代码快照，不含引擎、模型、原始模板资源和权重。原项目的默认配置未改。','',
 'Original 保存 4K 原始素材，Clips 保存两种手模的对照及回放。Cases 中每组的 FBX、Blender 和 AHP 是软件直接导出的 AutoHands 手模。template.bin 和 rebound.bin 是同一 UE 骨架的两次实机读回。Checks 内每组的 same.npz 包含同帧参考和预测的关节位置、误差、有效标记及遮挡。','',
 '仅供本机研究和检查。所用 UE 模板和外部模型分别遵循各自许可。']
 (D/'Report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':report()
