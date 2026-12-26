# S3 · 从双机拍摄到按 E 拿放

[本机第一人称试玩](Play.cmd) · [原时钟回放](Replay.cmd) · 三轮实机（本机 `Results/Object01/UE/S3-Play3/UE.mp4`） · 五个时刻对照（本机 `Results/Object01/UE/S3Proof/S3-Contact.jpg`）

## 操作

试玩按 E 拿起，持有阶段可以等任意时长，再按 E 放回。空格暂停，V 切换视角，待命时 1/2 切换杯径，T 切换原位和偏置。R 重置，H 隐藏界面，Esc 退出。回放按原始采样时钟循环，左右箭头逐帧、空格播放。两个脚本使用本机 UE 5.9 独立进程及本次生成的本地数据。

## 受控输入和校准

- 采集前核对已有 R1-Normal 的源码、手模与动作流。隔离复制到 S3Stage，只改镜头与只读记录。UE 以固定时钟重复播放前 170 帧，覆盖完整一轮拿起、等待、落桌、松开和撤手。A、B 真实视口各为 1920×1440，30 fps，无 HUD 或音轨。两次实机骨骼回读与原 R1-Normal 对应帧字节一致，杯子与控制状态逐帧相符。S3Source/Reference 只给评分使用。它是已有程序动画，尚无真人或跨动作结论。
- 识别输入只用 S3Source/Input 的 A.mp4、B.mp4 及单独的 S3Source/Auxiliary/v2 校准。初版相机缓存中的名义 48°、46° 在当前 4:3 画幅下需修正。S3Lens02 同机位从 UE GetProjectionData 输出逐帧投影矩阵，实际水平视场 36.93054°、35.31838°，焦距 2874.927、3015.492 像素，主点 (960,720)。基于实际投影重跑 A2、B2。旧版焦距及其结果保留，不用于正式回放。B 起止杯底裁切，独立 Bwide 仅做取景对照，未替换 B。S3Raw/S3-A2 和 S3-B2 是未经握姿适配的独立手部 UE 回放，取 UE/poses.bin 回读。
- 原位、缩径、偏置、组合四档分别保存到 Results/Object01/UE 下 S3-Normal、S3-Small、S3-Offset、S3-Both，按原始 A 镜头和识别的同一时钟逐帧重演。原始识别的杯底局部 AHP、Motion.csv 与控制事件来自 Grip/S3。S3Player 只复用项目中的几何、读入与计量模块，未复制源动画控制逻辑。回放按源帧使用目标解算，不以原始评分数据补缺。
- 试玩读取识别端事件确定拿放和等待的分界。控制器真实处理 E、V、空格、切档与 R 事件，自动验证由游戏进程注入。S3-Play 与 S3-Play2 均保留落点累积的失败，第二版只补场景背景和调整外侧镜头。两版 UE-pose.bin、control.csv 完全相同。交付的 S3Player3 仅在原位按 E 模式对平稳落点做修正。有效水平偏差不超过 1 厘米、桌面高度差不超过 2 毫米、落桌后位移不超过 1 毫米，且有可靠的持有与落稳证据时，从最高点到落桌平滑消除水平残差。更大偏移保留，回放不改。
- S3-Play3 包含 897 帧、三轮独立控制器拿放，两次原位连续、一次缩径移位。持有 7.00、0.83、1.67 秒。运动与持有中共暂停 30 帧，第二次无需复位，落点水平偏差在输出精度下均为 0。峰值总修正 2.136 毫米，逐帧额外变化最大 0.106 毫米。1000 次累积试算为数值复核。实际交付 cmd 启动验证添加离屏与自动退出参数，未模拟真人键盘输入。
- 记录见 游戏验证（本机 `Results/Object01/UE/S3-Play3/verified.json`） 和 原位检查（本机 `Results/Object01/UE/S3-Play3/home.json`）。control.csv 对应当前输出帧与识别帧，runtime.csv 包含输入、相机、握持和杯腕世界变换，长度厘米，四元数 XYZW。UE-pose.bin 每帧 int32 帧号与 66 个 float32 的 XYZ、XYZW 七元组，骨序见 bones.txt。dock.csv 单列游戏控制对解算轨迹的额外水平修正。

## 复核

项目自带的 Python 使用 -B 执行上级 Code/check_s3_play.py 加独立运行目录名，Code/check_home.py 用于原位误差检查。BuildS3.ps1 和 CaptureS3.ps1 生成隔离拍摄工程与视口。Code/seal_s3.py 核对与封存初始录制，Code/lens_s3.py 单独发布校准版。BuildS3Player.ps1 无参数生成初版，加 -Room 生成第二版，加 -Dock 生成第三版。RecordS3.ps1 用 -Run S3New -Mode Play -Dock 重新生成试玩证据。旧文件夹禁止复写。
