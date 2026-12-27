# Interaction01 · Vision2

从 [Vision](../Vision/README.md) 的封版独立复制。沿用[任务接口](../Pipeline/Contract.md)。完整工作区里用下列命令，结果目录须是新路径。

```powershell
& .\FlowHMR\runtime\python.exe -B -X utf8 .\Project\Next\Interaction01\Vision2\Code\solve.py --job $job --hands $hands --out $vision
& .\FlowHMR\runtime\python.exe -B -X utf8 -m unittest discover -s Project/Next/Interaction01/Vision2/Code -p 'test*.py' -v
```

## 改动和限制

- 普通轮廓、细长轴首帧初始化失败后，重新从整片开始，在框选邻域寻找相对背景的亮度和色彩差异、多色区域或边缘闭合证据。允许短暂延迟建立跟踪。若局部始终无信息或只有一帧闪现，不生成持续轨迹。
- 遮挡后通过唯一的区域模板匹配和局部轮廓确认重定位。双向光流只能短时提供推算，缺乏有效观测时保留缺失。重建区间只按估计发布并标记 partial。纹理重复、背景相似、强遮挡或长时离画未必能找回正确物体。
- 短缺口的时长以缺失采样数为准。保持 0.16 秒的上限，速度使用前后观测时刻的实际间隔。大幅跳转、相邻运动矛盾、切镜或投影冲突时不跨接。查 `evidence.json` 的 `geometry[].gap` 和 `tracks`。单机仍按估计空间处理。
- 16 项合成测试通过。开发回归复用四组各自已核验的 8.2 手部输出，均有结果。道具观测、估计、缺失依次为 A01 的 0 / 342 / 2，A02 的 134 / 33 / 0，A03 的 50 / 36 / 9，A04 的 36 / 0 / 0。A01 因运动冲突新留两帧缺失。A02 的四帧短缺口保留为推算。A03 细长物仍有断段，无法据此确认松手。
- 四组开发样例首帧原检测均可用。新初始化分支仅在合成序列自检，能否推广需独立资料验证。本组未运行独立盲测、UE 或重新识别 8.2。
