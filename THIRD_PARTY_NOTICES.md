# 第三方代码与资源

[MIT 许可证](LICENSE)适用于本仓库中 FlowLab 自有代码和文档。已经标注其他来源或许可的部分保留各自的权利声明。

## 仓库中保留的第三方内容

| 路径 | 来源与范围 |
|---|---|
| [FlowHMR](FlowHMR/) | [FlowHMR](https://github.com/flowhmr/flowhmr) 与 [FlowHMR-Windows](https://github.com/xiaoerofficial021-collab/FlowHMR-Windows) 0.5.1 的部分文件。保留 [Apache License 2.0](FlowHMR/LICENSE) 和[上游分发说明](FlowHMR/THIRD_PARTY_NOTICES.md)。FlowLab 修改了 `tools/windows/desktop.py`、`start-web.ps1`、`stop-web.ps1`，用于桌面集成和版本隔离。上游清单描述完整 Windows 包，部分路径仅在该包内存在。 |
| UE 工程内带 Epic Games 版权声明的模板文件 | 保留文件头和 [Unreal Engine 的适用条款](https://www.unrealengine.com/eula/unreal)。本仓库包含项目描述和项目源码，不含引擎、示例角色网格和项目 Content 目录。 |

## 完整工作流另行需要

运行环境、检查点、FAH、HaMeR、MANO、SMPL 系列数据、Blender 及其插件、FFmpeg、WebView2、UE 和其他外部依赖请按各自来源的条件获取。见[依赖说明](Project/Map.md)与[环境恢复](Project/VersionControl.md)。根目录许可不为这些外部组件或个人录像、角色模型、游戏画面、动画资产授予再分发权。

项目中的数据格式、对照方法、汇总数字与本机文件名用于说明如何复核。开发者需要自行准备获准使用的输入。请勿在公开问题或贡献中附带原始录制包、手部尺寸档案、私有模型、授权凭据或未脱敏的日志。
