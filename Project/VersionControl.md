# FlowLab 版本管理与本机恢复

[先读项目开发总计划书](../项目开发总计划书.md) · [GitHub 私有仓库](https://github.com/yatialie/FlowLab) · [目录与依赖](Map.md) · [任务记录](Next/Template.md)

**首个归档标签为 `baseline-20261221`，主分支为 `main`。** 标签标记 2026-12-21 的源码与研究记录，软件的 0.1 等版本仍按总计划执行。本机工作根目录为 `C:\FlowLab`。仓库面向项目开发者，授权范围和本机素材仍由各自来源决定。

首个单机 LiDAR 试用版标签为 `desktop-v2026.12.22.1`。双机指尖版为 `desktop-v2026.12.22.3`。升级入口时同步更新 UI01–07、桌面宿主与对应脚本。UI07 依赖本机手部绑定骨架和蒙皮数据。合并时以本机 FlowHMR-Windows 0.5.1 为基础，覆盖已跟踪的桌面宿主与启动脚本。运行 `Tools\CreateShortcut.ps1` 创建当前用户的 FlowLab 快捷方式，启动器与 `01_FlowHMR.cmd` 共用。旧运行库、历史任务、研究用 UE 工程与素材仍独立保留。

## 1. 克隆能拿到什么

| 跟踪内容 | 仍需另行准备 |
|---|---|
| 总计划、交接、桌面扩展、FlowHMR 桌面宿主的本地修改版、上游许可与依赖清单 | FlowHMR-Windows 0.5.1 分发包、Python / CUDA 运行环境、HaMeR、MANO、SMPL+H 等 |
| 主要全身脚本、AutoHands 各代程序、LensLab 和 Dual01 算法、UE 项目描述和 C++ 源码 | FAH、权重、人体与手部模型、骨架几何、校准数组、原始 UE Content、构建工具及编译结果 |
| Game01 的评分程序、库清单、逐项分数和选定签名，视野、遮挡、普通游戏、双机报告与统计 | 原片、私人视频、UE 动画资产、道具、真实录制、逐帧数据、独立播放器、工作副本和历史任务 |
| 去掉本机令牌的 UE 配置样例、少量已核对的独立场景默认配置 | 其他机器设置、原配置、安装包、插件压缩包、日志、缓存及外部路径 |

部分历史报告中的本机视频和资源链接在 GitHub 上不可用。总计划书中的文件链接均应能在源码仓库定位。需要完整复现时，保留本机原件和另行管理的授权备份。不要仅凭这个仓库删除本机文件。

## 2. 在没有模型的机器上检查

使用 Git 与 Python 3.10 或更高版本，在空闲父目录执行。不要把克隆目标指定成已有工作目录。

```powershell
git clone https://github.com/yatialie/FlowLab.git FlowLab-source
Set-Location -LiteralPath .\FlowLab-source
git status --short --branch
python -B .\Project\Tools\check_repo.py
```

[检查程序](Tools/check_repo.py) 对 **Git 暂存区** 读取文件清单和原始字节。干净克隆的暂存区就是当次提交。它核对入口、总计划书链接、封存源码摘要、20 条动作汇总和几组关键数字，并筛查常见二进制、凭据和个人目录。它无法保证识别每一种敏感信息。仍需人工查看本次差异，首次导入额外核查所有纳入的文件类型和目录。程序不会读取被忽略的模型，不启动 UE，不执行新的动捕。

## 3. 恢复完整运行环境

1. **先确定目标。** 优先在独立目录核对版本历史，不在运行中的共享工作区覆盖安装或强制切换提交。部分脚本写明 `C:\FlowLab`，另一路径运行前要检查实际写入位置。
2. **全身环境。** 根据 [本机说明](Map.md) 和 [FlowHMR 版本](../FlowHMR/FlowHMR-Version.txt) 准备匹配的 [上游 Windows 包](https://github.com/xiaoerofficial021-collab/FlowHMR-Windows)，恢复本机授权的数据与依赖。保留仓库中的 `FlowHMR/tools/windows/desktop.py`，它包含 FlowLab 打开编辑器的扩展。上游版本升级时比较该接入点，再更新 [依赖锁](../FlowHMR/requirements-windows.lock.txt) 和实际版本记录。上游的 [许可](../FlowHMR/LICENSE) 与 [第三方清单](../FlowHMR/THIRD_PARTY_NOTICES.md) 一并保留。
3. **手部环境。** 恢复 `Hands/FAH-main`、`Hands/deps`、`Hands/mano`、`Hands/weights` 以及 `Hands/AutoHands8` 的 Assets、Models、Build 运行库和 Player。还原必要的本机路径指针和 [8.2 签名](Baseline/v82.json) 对应的原始快照。缺少素材时不要创建假文件或重写签名。
4. **制作与回放。** 准备匹配的 Blender、MMR、UE 5.9、FFmpeg 和构建工具。恢复已授权的 UE 内容与默认地图。`Project/ConfigTemplates` 按根目录镜像保存移除安全令牌后的 `.ini.example`。仅当目标配置不存在时，将对应样例复制到实际位置并去掉 `.example` 后缀。本机已有的配置不得被样例覆盖。编译产物和本机密钥另行生成。
5. **分级验证。** 克隆先过代码检查。恢复完整依赖与本机基准后再跑总计划第 1 节两项检查。需要恢复 Game01 时，校验清单还依赖测试库和原始回放数据。最后使用 [01](../01_FlowHMR.cmd) 对获准短片执行全身和手部任务，核对 Blender、UE 游戏模式与导出。未跑完的步骤写为待验证。

## 4. 日常开发与合并

- 先读总计划书、`git status --short --branch` 和相关记录。避免在多个会话共用的同一目录直接切分支或覆盖别人已暂存的文件。需要独立分支时，可在独立路径使用 `git worktree add -b dev/A01 ..\FlowLab-A01-source main`，仅在路径和分支空闲时使用。代码工作区不含运行库。
- A01 等运行副本在本机 `Hands/Dev_*`，默认不跟踪。保留修改的源码或有上下文的差异补丁到 `Project/Next/方向/编号/Code/`，记录适用基准和复测。不要把只位于忽略目录里的改动当作已归档。对进入主线的新模块补充明确的 Git 跟踪规则。
- `.gitignore` 默认只收录指定位置的开发文件。新文件用 `git check-ignore -v -- 路径` 和 `git ls-files -- 路径` 核实。Git 属性保留封存文件的逐字节换行。避免用编辑器批量格式化旧基准。原始 8.2 和 Game01 R01 源码默认只读，变更算法用新目录和版本编号。
- 先核对 Git 状态，然后只添加此次任务的明确路径。下列示例适用于总计划更新。实际提交内容与用户授权一致，推送前确认远端仍是私有项目。共用机器应检查暂存区中是否存在他人的工作。

```powershell
git status --short --branch
git diff --cached --name-status
git add -- 项目开发总计划书.md
git diff --cached --stat
git diff --cached --check
.\FlowHMR\runtime\python.exe -B .\Project\Tools\check_repo.py
git commit -m "docs: 更新 FlowLab 研发进度与下一轮验收"
git push origin HEAD
git status --short --branch
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

示例最后一条用于核对主分支。开发分支改为实际远端分支名。推送被拒绝时先查看远端新增内容，不强行覆盖。已共享的提交需要撤销时，优先用新提交恢复先前实现。旧分支与标签不承载用户原片、大模型或业务密钥。

## 5. 发布前自查

- 记录代码提交、输入与模型摘要、对照条件、测试分母、退步、实际 UE 播放和未完成项。审片材料使用本机相对路径。
- 版本号只用于已确认的整体发布。通过试用前的内部候选另行标注。新增基准使用新清单，旧结果保留。
- 在提交前检查忽略项和差异。任何权重、令牌、授权资产、带身份的任务信息或敏感路径都应留在本机。发现外泄风险时停止发布该项，先处理受影响的凭据和文件。
- 日常推送范围仅限本项目。仓库的私有状态不意味着上游模型、素材或其他组件已有再分发许可。
