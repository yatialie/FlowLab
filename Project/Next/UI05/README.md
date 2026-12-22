# UI05 · 全身角色模型导入

2026-12-22 · [试用说明](../../../使用与验收.md) · [01 桌面](../../../01_FlowHMR.cmd) · [左侧入口实测](../../../Results/UI05/R03/Checks/Motion.png) · [原片与工作台对比](../../../Results/UI05/R03/FlowLab-Compare.mp4) · [含蒙皮的动作 FBX](../../../Results/UI05/R03/Checks/Retarget.fbx) · [Blender 回读](../../../Results/UI05/R03/Checks/Retarget.json)

## 已可使用

左侧「导入角色模型」常驻全身模式。没有动作时先读模型，桌面将模型与读到的外置贴图存入本机角色库，生成 3D 动作或打开历史任务后可点「选用此角色」。已有动作时直接进入原生角色选择与应用流程，支持取消、库中重选、手工重定向及恢复 SMPL-H。浏览器单独上传仅在当前页面临时保留，不会复制到桌面库。手部和 LiDAR 不显示此卡片。

实测角色已保存到本机角色库。用户要求保留输入外观。原 FBX 和角色库文件逐字节相同，没有额外服装或替换材质。未改动其他任务的角色选择。全身动作视口的「骨架」默认显示源动作，体型与目标角色不同，卡片会提示如何关闭。

## 特殊骨架和外部依赖

这份 FBX 在原加载器中报告尺寸异常。身体有 68 个权重组，部分四肢分成扭转和拉伸骨，眼球和牙齿还存在重复的头部父变换。第一次适配出现头部附件漂移。修正后用原绑定坐标建立 52 骨骼人形，合并分段影响，每个顶点最多保留四个权重并重新归一化。原控制骨架保留在入库文件中，导出的动作使用适配骨架。形变仍可能与原控制器有所不同。先前的临时服装测试已撤出角色库，归档在本机 Superseded 下。

[桌面读取](../../../Tools/Desktop/UI05/bindings.py) 只处理通过原文件选择器或角色库签发的有效模型。原文件、库内转存和纹理读取沿用 FlowHMR。预览与 FBX 导出根据原件完整 SHA-256 查找本机 `Results/UI05/Bindings/<摘要>.fbx` 和同名 JSON，核对两份摘要。没有匹配时使用原加载器。模型改动后需重新核对骨架。仅复制源码无法恢复特殊骨架，迁移时还需带上本机角色库与对应的两份适配文件。浏览器临时上传不走桌面适配，原始测试文件请从 01 选择。

## R03 复测

- 用两个历史 QuickCheck 任务验证普通 FBX，再使用用户文件与 66 帧、30 fps 的既有深蹲结果。测试服务在临时目录复制任务和隔离角色库，使用与 01 相同的 Flask 扩展。本机 Chrome 自动测试用预先签发的文件选择结果代替操作 Windows 文件对话框。覆盖无动作时选文件、载入历史、直接导入、坏文件提示、入库去重、应用、重开、恢复、导出和切换模式。
- Blender 4.5.17 回读原文件、绑定文件和导出的 FBX。适配前后四个网格的顶点数、面数、UV、材质槽和五条贴图路径相符，身体 78,405 个顶点按米换算后最大单坐标差约 0.00021 mm。外部贴图未齐，不能确认贴图还原。角色动画有 52 骨骼、4 个网格，逐帧检查全部 66 帧骨骼矩阵有效，眼球和上下牙齿均跟随头部。未重新识别视频或修改动作。
- 对比片左侧使用原片 960 × 540，右侧用工作台线框模式按帧录取，关闭原动作骨架叠加。时间轴从第 1 帧到第 66 帧，先原速再半速，未插值补帧。测试录制关闭了自动生成缩略图。8.2 基准只读校验通过。
- 只验证了上述全身 FBX 和短片。VRM、PMX 沿用原加载器，未另测。自定义角色没有接入一键 UE，尚未验证多人、多动作、面部和完整材质。下一步另取常见骨架和含外部贴图的样本复验。

## 复测命令

从项目根目录运行。先设置 FLOWLAB_CHECK_BODY_JOB 和 FLOWLAB_CHECK_FBX_JOB 环境变量，分别指向可供测试的 QuickCheck 全身任务编号与可选 FBX 样例任务编号。将 `$source` 指向原始 FBX，`$env:PLAYWRIGHT_CORE` 可指向本机安装目录。准备脚本仅供这套特殊骨架离线重建，拒绝覆盖已有文件。测试会更新本机 R03 的检查文件。

```powershell
$blender = "$env:LOCALAPPDATA/BlenderPortable/blender-4.5.17-windows-x64/blender.exe"
$hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
$target = "C:/FlowLab/Results/UI05/Bindings/$hash.fbx"
if (-not (Test-Path -LiteralPath $target)) {
    & $blender --background --factory-startup --python-exit-code 1 --python Project/Next/UI05/Code/prepare_arp.py -- $source $target
}
$env:UI05_WIRE = '1'
$env:UI05_MOVIE = '1'
.\FlowHMR\runtime\python.exe -B Project/Next/UI05/Code/check.py $source
& $blender --background --factory-startup --python-exit-code 1 --python Project/Next/UI05/Code/verify.py -- $source $target C:/FlowLab/Results/UI05/R03/Checks/Retarget.fbx
```
