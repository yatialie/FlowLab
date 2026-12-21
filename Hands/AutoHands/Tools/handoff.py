"""Local distribution manifest and instructions. Does not change tracks, detections, or calibration."""
from suite import *
from challenge import updated
from collections import Counter
import os
titles={'Tiles':'磁力片拼搭','Staple':'纸张整理与装订','Zip':'棋袋取棋与摆棋','Desk':'桌面收纳','Braid':'双手编绳','Domino':'排列多米诺骨牌','Cases':'卡片装拆','Crochet':'钩针近景'}
keys=['Domino','Cases','Desk','Zip','Braid','Crochet','Tiles','Staple']
def read(p):return json.loads(p.read_text(encoding='utf8'))
def publish_notes():
 check=OUT/'Checks';main=read(check/'Held.json')['Total'];v=main['fusion']
 table=[];total=0;seconds=0.;over=0;fills=0;recovered=0
 for k in keys:
  d=read(OUT/'Cases'/k/'summary.json')
  n=int(d['frames']);total+=n;duration=d['duration'];seconds+=duration
  over+=d['intersections'];fills+=sum(d['shortFill']);recovered+=sum(d['reverseOnly'])
  label='外部近景' if k=='Crochet' else '追加测试' if k=='Cases' else '首轮留出' if k in BLIND else '开发'
  table.append(f"| [{titles[k]}](Clips/{k}-Compare.mp4) | {label} | {duration:.1f} s | {n:,} | {sum(d['shortFill'])} | {sum(d['unresolved'])} | [实机](Clips/{k}-UE.mp4) · [工程](Cases/{k}/{k}.blend) · [FBX](Cases/{k}/{k}.fbx) |")
 doc=['# AutoHands · 长视频测试','',
 '[打开同步审片](Review.html)　·　[识别新视频](01_AutoHands.cmd)　·　[打开独立 UE 场景](02_UE.cmd)　·　[操作说明](使用说明.md)　·　[详细实测](测试记录.md)','',
 f"共 {len(keys)} 段，{total:,} 帧，合计 {int(seconds//60)} 分 {seconds%60:.2f} 秒。动作由画面驱动，没有人工摆姿势、补关键帧或为每段指定抓取时刻。所有案例使用同一副手模和固定场景。UE 直接读取同一份求解轨迹。Blender 工程和 FBX 是可编辑的并行导出。",'',
 '## 怎么看','',
 '1. 优先看多米诺和卡片。一个动作持续近三分钟，另一个用来检验规则固定后的新画面。','2. 点击“左手放大”或“右手放大”，按空格暂停，用方向键逐帧。橙色点来自软件自身，按 E 循环跳转。设备参考的高误差菜单是事后检查。','3. 运行 02_UE.cmd 进入打包的 UE 5.9 场景。按 Tab 换片，按 V 转侧面，按 H 隐藏信息。播放器不依赖本机编辑器，需保留 Player/Windows 整个目录。','4. 下一个视频直接拖至 01_AutoHands.cmd 或本机 C:\\FlowLab\\05_AutoHands.cmd。默认同时导出动作、Blender、FBX 和高清对比片。要回读导出的 FBX，可把它拖到 04_OpenFBX.cmd。','',
 '| 点击片名看完整对比 | 用途 | 时长 | 视频帧数 | 插值手帧 | 画外或未解手帧 | 单独打开 |','|---|---|---:|---:|---:|---:|---|',*table,'',
 '手帧按单侧手统计。缺失不等于漏检，例如钩针片开头约五秒是字幕和空背景。没有参考标注时，无法把离开画面和真实漏检完全分开。','',
 '## 结论和边界','',
 f"- 四段首轮留出的 {v['validTips']:,} 个可核对指尖中，按手腕对齐后的误差小于 20 毫米的比例为 **{v['tip20']:.1f}%**。原流程为 {main['base']['tip20']:.1f}%，只校准视角的 FAH-S 为 {main['camera']['tip20']:.1f}%。额外做设备关节定义转换得到 {main['aligned']['tip20']:.1f}%，该分数与 UE 原生轨迹分开。",'',
 f"- 最终输出仍有 {over} 个整帧检出局部交叠，具体时刻见测试记录。分区未覆盖所有褶皱。追加的卡片和钩针两段未计入四段首轮成绩。",'',
 '- 单目视频的绝对深度、遮挡下的指尖和紧握形状仍不稳定。镜头视角对这批样本影响很大。道具只保留在输入画面中，UE 未自动生成实体物件或抓握约束。','',
 '- 这些是离线处理和固定步长游戏采集。本轮测试来自实录。游戏录像的角色造型适配、实时捕捉和跨电脑运行仍需单独验证。','',
 '## 复现','',
 '已确认独立播放器能在本机切换并播放全部八条轨迹。部分输入会有重复检出和手指变形。手腕长期离开画面的钩针片暴露了明显误识别，按压力测试保留。原始抓握对齐情况以同步画面为准。','',
 '工作目录为 C:\\FlowLab\\Hands\\AutoHands。Checks 保存分步统计、软件版本校验值、原始留出推理和回读检查。Cases 中的 Hands.npz 保存最终输入轨迹，review.csv 是自动标记。Tool 中的源码快照包含 C++、Python、Blender 手模、UE 关卡和本机网格检查模块，未附带第三方识别权重和整套运行环境。','',
 '所有文件只用于本机非商业研究。请查看[素材来源与使用限制](来源与复现.md)。']
 (OUT/'先读我.md').write_text('\n'.join(doc)+'\n',encoding='utf8')
 print('SUMMARY',total,seconds,over,fills,recovered)
def source_notes():
 files=R/'Check'
 first=read(files/'challenge.json')['files'];current=updated()
 old=files/'pipeline-at-challenge.py.txt';new=R/'Tools/pipeline.py'
 assert sha(old)==first['pipeline.py']
 assert old.read_bytes().replace(b'time,json,subprocess',b'time,json,tempfile,subprocess')==new.read_bytes()
 assert all(first[k]==v for k,v in current.items() if k!='pipeline.py')
 changes=dict(heldSource=sha(files/'locked.json'),secondTest=sha(files/'challenge.json'),current=current,changedFiles=['pipeline.py'],change='Added import tempfile for video recording after the fresh benchmark. All estimator and geometry files match the frozen versions.')
 (OUT/'Checks/final_software.json').write_text(json.dumps(changes,indent=2))
 copy(old,OUT/'Checks'/old.name)
 names0={**SOURCES,'Cases':'sleeve_unsleeve_cards/2'}
 notes=['# 素材来源与复现','',
 '## 本机研究范围','',
 '请勿把这个目录作为可发布的商业资产包。原始视频与权重均保留各自的使用条款。文件均留在本机，没有上传、公开发布或接入其他游戏。','',
 '- [EgoDex 官方说明](https://github.com/apple-aiml-research/ml-egodex) 与 [论文](https://arxiv.org/abs/2505.11709)，Ryan Hoque、Peide Huang、David J. Yoon、Mouli Sivapurapu、Jian Zhang，2025。数据按上游说明为 CC BY-NC-ND。选自 test.zip 的视频和设备记录用于本机非商业分析。合成对比仅供本地复查，不公开传播。','',
 '- [How to crochet sl st turning into ch](https://commons.wikimedia.org/wiki/File:How_to_crochet_sl_st_turning_into_ch.webm)，Bastique，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。取自 Wikimedia Commons 原片，转为恒定帧率，去除声音，同步附上 UE 录制画面。上游 FAH 曾展示同一素材，故不作未见准确率证明。','',
 '- [FAH](https://github.com/noahcao/FAH)，Jinkun Cao。请遵守[权重条款](https://github.com/noahcao/FAH/blob/main/WEIGHTS_LICENSE)，只作研究和非商业评估。手部模板和配套资产沿用本机已部署的研究环境。[MANO](https://mano.is.tue.mpg.de/)、SAM、DINOv3、UE、手模及其他依赖仍适用各自条款。','',
 '- 镜头估计调用本机 [FlowHMR Windows](https://github.com/xiaoerofficial021-collab/FlowHMR-Windows) 随附的 VGGT-Omega。主流程不读取设备相机内参。异常时可以用 [GeoCalib](https://github.com/cvg/GeoCalib) 降级，并在本机记录提示。','',
 '| 目录 | 测试集原始编号 | 对应动作 |','|---|---|---|']
 for k,v in names0.items():notes.append(f"| {k} | \`test/{v}.mp4\` | {titles[k]} |")
 notes+=['','Zip 沿用数据集目录代号。实际内容为从袋中取出棋子并摆放棋子。片名按画面纠正，未修改该片的输入帧。','',
 '## 文件关系','',
 '1. 输入原片通过 FFprobe 核对时间戳。原生恒定帧率 MP4 保留不动。WebM 或非恒定帧率会创建本地中间片。相同模式的重复识别均使用本机相同的 FAH 权重。','2. 镜头估计、正向推理及反向镜像推理分别运行。正向可信时优先正向。有限的短缺口可以补帧。额外的边缘规则处理一只手被认作两只的情况。','3. 使用解剖约束和双手几何求解，再检查蒙皮表面。由一个解同时导出手部轨迹、UE 动作流、Blender 及 FBX。UE 录制由独立程序直接播放动作流。','4. 检测与重定向没有读取 HDF5。score.py、aggregate.py 等事后脚本才读取参考。fit_convention.py 只从开发片的设备记录拟合共享的 200 个三维偏移系数，得到单独评分口径，不参与 UE 骨骼驱动。','5. 初次留出记录在 Checks/FirstPass，原始输入与中间数据在本地 AutoHands/Data、Bench、Runs、Reruns 与 UserRuns。Studio 入口可处理下一条视频。研究数据的 HDF5 读取库只在 Bench/packages 内使用。','',
 '## 版本与编译','',
 '第一轮签名为 Checks/locked.json 与 Checks/geometry.json。后续签名为 Checks/challenge.json，追加测试结果在 Checks/unseen.json。新增的录制入口曾缺少 tempfile 导入，修复后的文件与封存代码仅有该导入差异。见 Checks/final_software.json。','',
 '本机常规使用无需重新编译。源码备份按 AutoHands 的本机目录结构组织，默认与 FAH-main、weights、mano 同级，FlowHMR 放在其上一层。不要直接覆盖现有工作目录。源码内不含训练集、识别权重、Blender 程序、引擎或完整编译工具链。','',
 '如需开发，手模资产程序为 Tools/rig.py、Tools/enhance_skin.py，碰撞模块为 Tools/skincheck.cpp，UE 模块在 NightShift/Source，游戏关卡为 /Game/Watch/L_Ego。Build/compile.ps1 与 Build/ship.ps1 使用这台电脑已配置的 MSVC、Windows SDK 和 UE 5.9。可把 Cases 中的 .ahp 文件复制到工程的 Content/Takes 再以游戏模式运行。']
 (OUT/'来源与复现.md').write_text('\n'.join(notes)+'\n',encoding='utf8')
if __name__=='__main__':publish_notes();source_notes()