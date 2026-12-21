"""Collect the local AutoHands 7 build. Excludes external weights, user input, caches and licensed footage."""
from deliver7 import *
from datetime import datetime,timezone
from badges import states
import re,sys,shutil
ZIP=OUT/'Source/AutoHands7-Source.zip'
LIVE='GameLive.log'
def receipts():
 QA.mkdir(exist_ok=True,parents=True)
 files=['Original4.csv','Original4.json','Original4-coverage.json','Fresh5.csv','Fresh5.json','Fresh5-coverage.json','covered.csv','covered.json','final_mask_test.json','heldout_lock.json','heldout_end.json','reconstruction_lock.json','active_lock.json','gate_before.json','rig_comparison.json','mesh_pair_qa.json','encoder.json','geometryCache.json','Arcade-blender.json','Lab-blender.json']
 files+=['Arcade-determinism.json','Lab-determinism.json','digits.csv','digits.json','rig_mask_test.json','reprojection_lock.json','reprojection_retry.json','reprojection_input.json','reprojection_end.json','reprojection_results.json','reprojection_rigs.json']
 for f in [C/k for k in files]+[R/'Bench'/k for k in ['game_audit.json','occlusion.json','sweep.json','heldout_screen.json','heldout_panel.npy','Arcade-ids.json','Lab-ids.json']]+[R/'Models/sequence.json']+list(C.glob('*-strain.json')):
  copy2(f,QA/f.name)
 playlog=get(R/'Revision/Checks/Running.json')
 lines=[]
 for key in titles:
  job=playlog[key]
  assert job['clip']==sha(paths(key)[3]/(key+'.ahp'))
  assert any(f"through {job['seconds']:.4f}" in s for s in job['messages']) and any('LogExit: Exiting.' in s for s in job['messages'])
  lines.extend(job['messages'])
 (QA/'LivePlayback.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
 trial=R/'UserRuns/20261220-185232-174e10ff/Export'
 if trial.exists():
  for q in ('Performance-sync.json','runtime.json','summary.json'):
   copy2(trial/q,QA/('user-trial-'+q))
 second=R/'UserRuns/20261220-192332-abae8234/Export'
 if second.is_dir():
  for q in ('Performance-sync.json','runtime.json','summary.json','clear-rigid.json','delivery-between.json','releases.json'):
   copy2(second/q,QA/('contact-trial-'+q))
 for key in titles:
  src,rt,store,dest,path,cache=paths(key)
  if (path.parent/'domain.json').exists():copy2(path.parent/'domain.json',QA/(key+'-domain.json'))
  if (rt/'Selected/exposure.json').exists():copy2(rt/'Selected/exposure.json',QA/(key+'-exposure.json'))
  for name in ['optics.json','presence.json']:
   if (path/name).exists():copy2(path/name,QA/(key+'-gate-'+name))
 for p in ('使用说明.md',):
  copy2(R/p,OUT/p)
 heading();benchmark()
def provenance():
 src="""# 录像、模型与复现

[审片](Review.html)　·　[详细结果](测试报告.md)　·　[软件用法](使用说明.md)　·　[程序与 UE 工程快照](Source/AutoHands7-Source.zip)

## 输入片段

| 录像及来源 | 使用区间 | 归档信息 |
|---|---|---|
| [Boneworks footage](https://archive.org/details/boneworks-2)，署名字段为 Me | 37 分 45 秒至 40 分 45 秒 | Boneworks 1.mp4，归档标注 [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/) |
| [Half-Life: Alyx，HTC Vive 初次体验 Part 1](https://archive.org/details/2020-03-23-half-life-alyx-htc-vive-my-first-time-playing-part-1)，Xusder | 32 分 10 秒至 34 分 10 秒 | 2020-03-24 02-25-03.mkv，归档标注 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

主片从原始文件读取所需的连续字节区间和索引。第二段源文件完整读取并校验 CRC。两段均按时间戳取样至 60 fps，保留 1920 × 1080 的画面范围，去音频，段内没有剪切或调速。离线对比片在原有画面外加状态栏和帧号。暗部增强只供软件内部查找候选，不改左侧录像的亮度。两段原始输入的区间和摘要见 [主片](Checks/Arcade-source.json) 和 [暗光片](Checks/Lab-source.json)。

以上归档标注只反映上传者所填信息。游戏、录像与资产的权利属于各权利人。对照仅用于本机的非商业研究和评估，请勿上传或发布本交付包。另见 [Valve 视频政策](https://store.steampowered.com/video_policy)。右侧为本机独立 UE 关卡和手臂模型，未提取游戏模型、骨架、道具或关卡。

## 识别流程

1. 对 RGB 录像估算水平视角。FAH 分别做正向跟踪、逆向加镜像跟踪。根据候选的连续性、关节位置和图像支持程度合并双手。出现低亮度与低置信度时，自动启动候选复查。
2. 用单手局部坐标做姿势与手型校正。按五指分别记录可信程度，对图像证据不足的短缺口用相邻可信帧和运动一致性推算。光流只延续整体位置、尺度和方向。无证据的长缺口保留为空。
3. 固定角色骨长，解算前臂、腕部和手指关节，按模型表面检查穿插和两手前后关系。先检查每帧和相邻帧之间的四分之一、二分之一、四分之三处。发现跨手交叠时，自动搜索成对的刚性平移，在画面偏差和速度约束内挑选可用解。之后再用深度排序处理剩余问题。双手转为单手时平滑撤除避让。两段游戏的最终检查在同一镜头内每帧间隔采样八次。
4. 同一份动作输出至 Blender、FBX 和 UE 运行时动作流。UE 播放器直接读取骨骼变换，避免经 FBX 二次换轴或二次重采样。播放器、审片页和实际录像均保留原始时间线。静态手模沿用本机上一版的人体模板，重新优化了蒙皮权重。
5. 复核用的是打包版 UE 游戏视口。逐帧比对骨骼和动作流，解码同步片和单独 UE 片，将各画面的亮度缩小到 112 × 64，与相同帧号的源图和视口采集比对。额外在快速运动时比较当前轮廓与相差一、两帧的轮廓。这样的检查能发现明显的错帧和黑帧，无法证明原录像里的手势被正确估计。普通计时回放见 [运行记录](Checks/LivePlayback.txt)。

## 学习与测试数据

- 基础识别使用 Jinkun Cao 的 [FAH](https://github.com/noahcao/FAH) 和本地已安装的相机、手部模型。[权重许可](https://github.com/noahcao/FAH/blob/main/WEIGHTS_LICENSE) 与代码许可分开处理。相关上游包括 SAM 3D Body、DINOv3 和 [MANO](https://mano.is.tue.mpg.de/)。基础权重未重新训练。
- 使用 Apple 的 [EgoDex](https://github.com/apple-aiml-research/ml-egodex) 做离线手型和关节校准及实录评测。设备关节来自 ARKit 估计，局部误差包含设备和关节定义差异。原始数据适用其项目标注的非商业许可和条件。这里没有打包第三方视频数据集、设备标签或上游基础模型。
- 校准样本来自 part1、extra，111 条可用源片，94 个会话。四个小型网络各用 14,207 个单手姿势拟合，用分开的 2,330 个姿势验证。设备参考只用于校准训练和离线评价，不参与待测视频的求解。逐条分组见 [训练记录](Checks/sequence.json) 和 [会话检查](Checks/session_audit.json)。会话编号不重叠不能保证参与者互不重叠，也不能排除上游模型接触过相关数据。
- 最后一组旋转遮挡测试于 [冻结预测代码和权重](Checks/heldout_lock.json) 后生成。录入预测摘要后才按参考关节统计 [结果](Checks/final_mask_test.json)。这次锁定针对识别阶段。后续新增的双手几何避让及退出过渡独立验证，不属于锁定预测的一部分。人工只对两段游戏原片按固定间隔记录可见手数。没有手调任何动作、逐镜头参数、角色位置或物体接触关键帧。

## 本机复现

安装目录为 §C:/FlowLab/Hands/AutoHandsNext§。从该目录在 PowerShell 执行下列两行中的任意一行可从测试输入另建一份完整结果。默认精度优先，输入的画面、文件名之外不需要提供辅助轨迹。新输出目录按时间和随机标识创建。重复求解的耗时及浮点末位可能不同。

§§§powershell
.\\RunCLI.cmd ".\\Data\\Arcade.mp4"
.\\RunCLI.cmd ".\\Data\\Lab.mp4"
§§§

工程为 §NightShift/NightShift.uproject§，关卡是 §/Game/Watch/L_Ego§。播放成品用 [UE 独立程序](02_UE.cmd)，在编辑器里修改工程需要本机 UE 5.9 环境。本机实测使用 RTX 4070 Laptop 8 GB，未在 6 GB 显卡或其他电脑验证。源文件压缩包是本机增量快照，包含本轮求解器、学习到的修正参数、UE 工程、动作流和碰撞模块。压缩包依赖本机已有的 FlowLab 运行环境和权重。还原到另一份目录时，需保留原有的兄弟目录关系，并把交付包内 Windows 文件夹放到工程根下的 Player 目录。

- §Tools/pipeline.py§ 与 §Tools/studio.py§ 是处理和桌面入口。§Tools/articulation.py§ 调用基础模块 §Tools/production.py§，串联重定向、几何检查和导出。§Tools/rigid.py§、§Tools/clearance.cpp§ 与 §Tools/release_contact.py§ 只调整整手位置，不改手指角度或检出结果。
- §Tools/score7.py old new mask§ 读取本机保留的回归任务。§Tools/heldout_result.py§ 统计第三组遮挡样本。§Tools/screen_rig.py measure§ 统计受控遮挡在新旧手模上的结果。§Tools/synthetic_ue.py measure§ 重算渲染画面回测。§Tools/rig_compare_ue.py measure§ 用同一输入比较两个版本的手模。评测依赖已缓存的输入、参考数据以及各阶段输出。§Tools/evaluation7.py§ 单独做游戏手数抽查和会话检查。
- 交付目录中的 §Cases/*/summary.json§ 内，atLeastOne、bothFrames 只统计有本帧候选的手。playback 和测试报告的游戏输出帧数包含标记为推算的帧，两者不能互换。§Checks/Unfiltered§ 保存校正前的候选和筛选前的重建。
- 完整性清单为 [SHA256SUMS.txt](SHA256SUMS.txt)。它跳过清单本身和 UE 首次运行自动创建的 Saved 目录。适用限制见各原始项目的授权条款，当前只供本机研究。
"""
 (OUT/'来源与复现.md').write_text(src.replace('§',chr(96)),encoding='utf8')
def archive():
 ZIP.parent.mkdir(exist_ok=True,parents=True)
 paths=[R/p for p in ['AutoHands.cmd','RunCLI.cmd','OpenFBX.cmd','使用说明.md','NightShift/NightShift.uproject','Models/sequence.npz','Models/trust.npz','Models/sequence.json','Build/skincheck7.dll','Build/skincheck.dll','Build/clearance.dll','Build/clearance.ps1','Build/compile.ps1','Build/ship.ps1']]
 for file in 'align.npz anatomic.npy bones.json Contour.blend elastic.npy fine.npz nails.npz optimized.npy SK_Contour.fbx surface.json template.npz'.split():
  paths.append(R/'Assets'/file)
 for f in ['UnrealEditor-NightShift.dll','UnrealEditor.modules','UnrealEditor.uclasses']:
  paths.append(R/'NightShift/Binaries/Win64'/f)
 for folder in ['NightShift/Config','NightShift/Source','NightShift/Content/Watch','NightShift/Content/Takes']:
  paths+=[f for f in (R/folder).rglob('*') if f.is_file()]
 skip={'suite','publish','verify_release','release_notes','handoff','assemble','finish','results','external','extra_qc','integrity','metrics','retarget7','timeblocks'}
 paths+=[f for f in (R/'Tools').iterdir() if f.is_file() and f.suffix in ('.py','.cpp','.html') and f.stem not in skip]
 dest=ZIP.with_suffix('.writing')
 with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=4)as z:
  for file in sorted(set(paths)):
   entry='AutoHandsNext/'+file.relative_to(R).as_posix()
   if file.suffix=='.ini':
    val=file.read_text(encoding='utf-8-sig')
    z.writestr(entry,'\n'.join(l for l in val.splitlines() if not re.match(r'^\s*SecurityToken\s*=',l,re.I))+'\n')
   else:z.write(file,entry)
  for f in ['NOTICE','LICENSE','THIRD_PARTY_NOTICES.md','WEIGHTS_LICENSE']:
   z.write(R.parent/'FAH-main'/f,'ThirdParty/FAH/'+f)
  z.write(OUT/'来源与复现.md','本机复现.md')
  z.write(R/'Check/UI/test-final.cjs','AutoHandsNext/Check/UI/test-final.cjs')
  z.writestr('AutoHandsNext/Release.txt',str(OUT))
  z.writestr('AutoHandsNext/Gallery.txt',str(OUT/'Review.html'))
 with zipfile.ZipFile(dest,'r') as z:
  assert z.testzip() is None
  for f,s in get(C/'heldout_lock.json')['files'].items():
   a='AutoHandsNext/'+(f if '/' in f or '\\' in f else 'Tools/'+f).replace('\\','/')
   assert hashlib.sha256(z.read(a)).hexdigest()==s,a
  print('SOURCE',len(z.namelist()),dest.stat().st_size,flush=True)
 dest.replace(ZIP)
if __name__=='__main__':
 receipts();provenance();archive()
 print('READY',flush=True)