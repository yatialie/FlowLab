# FlowLab · 换视频生成交互动画

在本机双击 [Launch.cmd](../Launch.cmd)。启动器使用本机运行环境与 WebView2，无需启动服务。

## 换样

1. 选“单机”或“标定双机”，点击“选择 MP4”。在首帧拖框圈住道具。双机切换到机位 2，再选另一路并框选。已备好 [v1 任务](../Pipeline/Contract.md) 时可直接点“导入任务 JSON”。
2. 选长方体或圆柱体，按厘米填完整尺寸。目标道具默认沿用源形状和尺寸。取消勾选即可改形状、大小。用色块或 RGB 数值选目标颜色。
3. 选“动画适配”或“UE 原时钟回放”，点“创建并运行”。结束后点“打开审片”。仅检查输入时点“仅保存任务”，不会启动识别。

新任务默认选择 **Vision2 · 试验**，调用 [Pipeline2](../Pipeline2/Code/pipeline.py)。该版本在三段留出片中能生成诊断轨迹，尚未通过成品验收。请逐段对照原片人工复核，尤其检查持有、松开和遮挡。也可选择 **Vision · 原版**，继续调用 [原 Pipeline](../Pipeline/Code/pipeline.py)。切换版本不修改以前的结果。

适配阶段包含 8.2 手部识别，运行可能占用 GPU。UE 回放需要本机引擎与匹配的预编译 Runtime。不要与其他重任务并发。

## 拍摄与标定

- 选择固定帧率 MP4。每个视频只标首帧一个矩形，坐标可在画面下方复核，单位为原图像素。实拍有旋转元数据时先确认首帧方向。
- 单机可以留空未知标定，深度、旋转和尺度按估计判读。双机要提供同步视频，并在各机位填水平视场角和固定相机世界位姿。前三个数为 UE 世界位置 X、Y、Z，单位厘米，后四个数为单位四元数 qx、qy、qz、qw。两路共用同一坐标系。帧号一致不能证明曝光同步。
- 长方体填本地 X、Y、Z 三个方向的全长。圆柱填直径和高度，轴向为 Z。尺寸若为估计值，在制作记录中注明来源与估计精度。

## 找到结果

“打开目录”定位到本次批次，保存在 `Results/Interaction01/Launcher/Jobs/` 下。每个批次包含 `Input/job.json`、视频副本和运行选择 `launch.json`。运行后可看 `Result/Review.html`、`Result/pipeline.json` 及 `launcher.log`。部分结果与拒绝原因都会保留。

重新启动后，新任务默认使用 Vision2。导入本机启动器保存的 `Input/job.json` 时，界面从同一批次的 `launch.json` 恢复原视觉版本和运行范围。仅保存的任务默认运行至适配。点击“创建并运行”始终新建批次。要在原目录断点续跑，等原进程退出，按 [批处理说明](../Pipeline/README.md) 选用 `launch.json` 记录的同版入口和原批次的 `Input/job.json`、`Result`。

顶部工具按钮只打开本机已有入口。相关工具未安装时会提示，仍可选择视频、导入 JSON 和保存任务。

## 回归

在根目录运行 `& .\FlowHMR\runtime\python.exe -B -X utf8 Project/Next/Interaction01/Launcher/Code/test_launch.py`。输出的合成目录可作为 `node Project/Next/Interaction01/Launcher/Code/check.cjs` 的参数，需本机 Chrome 与 playwright-core。用 `& .\Deliveries\FlowLab-Interaction01\启动交互动画.cmd --check` 做原生窗口自检。该模式使用屏外窗口和合成素材，替代文件选择器，禁用真实推理、UE 与外部打开操作。截图与记录位于 `Results/Interaction01/Launcher/Test/` 的独立目录。
