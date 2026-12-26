# UI09 本机接口

宿主调用 `UI09.install(app)`。同源 GET `/workflow/` 及同目录 board.css、board.js、player.js、player.css、host.js。GET `/workflow/api/state` 返回 `{revision,requirements,jobs}`，可有 `warning`。POST `/workflow/api/update` 用 application/json，传 `{revision,op,...}`，返回完整新版 state。revision 为整数，冲突 409 需重读，错误体 `{error}` 为中文。时间用 ISO 8601，未知空字符串。id 为字符串。

与 UI01 一致，**POST 必带请求头 `X-FlowLab-UI: 1`**。GET 无需。仅支持本机同源，JSON 上限 128 KiB。

## Catalog 和页面共用字段

`catalog.collect(root: Path)` 返回 `{requirements:[...],jobs:[...]}`。以下为单项结构，除 id、title 外后端可补默认值。

- requirement 为 `{id,project,scene,title,priority,source,actions:[...]}`，priority 为 高、中、低，source 为 catalog 或 user。
- action 为 `{id,title,owner,stage,status,acceptance,blocker,blockedSince,next,updatedAt,source,input,jobIds:[],steps:[],conditions:[],evidence:[],issues:[],version,history:[]}`。stage 为下列工序 id。制作 status 为 待规划、进行中、已完成、失败、阻塞。acceptance 为 未决、待复验、退回、已通过。input 为输入说明字符串。
- steps 按 `plan,capture,solve,retarget,interaction,ue,review` 排列，项为 `{id,title,status,acceptance,note}`，同上枚举，interaction 另可 已跳过，必填原因 note。
- conditions 项 `{id,title,acceptance,note}`。issues 项 `{id,title,frame,seconds,note}`，frame 从 0 开始，可缺。
- job 为 `{id,title,mode,status,updatedAt,evidence:[]}`，mode 为 body、hands 或 lidar，任务状态用 `statusLabel || status` 展示。关联后 evidence 和 issues 自动并入动作并增加 jobId。动作另有 `jobStates`，记录任务标识对应的原始状态。关联不会自动完成制作或通过验收。
- evidence 项 `{id,title,kind,path,fps?,...}`，kind 约定 source（原片）、skeleton、ue（独立实机）、report、download。path 仅 Catalog 提供，根相对路径，限 Results（排除 UI09）、Deliveries、FlowHMR/output、Hands/AutoHands8/UserRuns，前端只收 url、missing、media（video/image/audio/html/download）及说明等字段。HTML 链接提供原目录本机打开指引，以保留相对资源。不得将路径传回。附加可选显示字段保留。
- version 为从 1 起的整数。history 倒序，每项 `{version,at,op,note,snapshot}`，snapshot 为操作前的完整动作（无 history，含当时证据）。查看旧版直接读取 snapshot。复验或恢复均产生新版本，保留历史。

## 更新操作

下列字段与 op、revision 平级。新增 id 由服务端给出，新建项追加至末尾。

|op|其余字段|
|---|---|
|createRequirement|project, scene, title, priority, actions（数组，元素为标题字符串或含 title, owner?, next?, input? 的对象，允许空数组）|
|updateRequirement|requirementId, patch（project, scene, title, priority 任意子集）|
|addAction|requirementId, title, owner?, next?, input?|
|updateAction|actionId, patch（title, owner, next, blocker, stage, status, input 任意子集），可另传 fromStep 指定输入变动起点，默认 capture|
|updateStep|actionId, stepId, patch（status, acceptance, note 任意子集）|
|updateCondition|actionId, conditionId, acceptance, note?|
|addCondition|actionId, title|
|linkJob / unlinkJob|actionId, jobId|
|accept / revoke / reject|actionId, note（验收结论、撤销或退回原因）|
|recheck / restore|actionId, note，可传 fromStep 默认 capture；restore 必传 version（历史整数版本号），recheck 可选 version，指定旧版则恢复并复验|

blocker 非空自动记开始时间，清空解除。变更输入、关联、退回工序等会将受影响结果和下游标为待复验。动作正式通过仅用 accept，须无阻塞、制作已完成、所有工序已完成且逐步通过（交互可注明原因跳过）、条件全通过、同组原片与独立 UE 视频可用，关联制作任务已完成且有效。合成对照、旧试玩和参考基准不能代替验收证据。revoke 后待复验，reject 后退回。已导出不代表已通过。

## 兼容字段与隔离

- Catalog 可返回 `warning` 字符串或 `warnings` 字符串数组，页面统一展示 state.warning。发现失败、资料缺失会提醒，已编辑的记录保留。jobs 保留 category、module、progress，参考基准不能代替正式验收依据。
- evidence 支持可选 `group`、`groupTitle`、`compare`、`reference`、`format` 字段。AHP1 骨骼流用 `kind:"skeleton", format:"ahp", media:"download"`，同源 fetch 读取 url。额外仅放行 Catalog 点名的 `Project/Next/D-Evaluation/Game01/` 下 Report、Library、Runs/R01 内证据，不能按目录任取文件。对齐的实机骨骼 CSV 保留 `format:"ue-poses-csv"`、`role`、`startFrame`、`frames` 和 `fps`，见 [Catalog](Catalog.md)。
- `FLOWLAB_WORKFLOW_DIR` 仅隔离状态存储，须位于 Results/UI09 内。测试使用其中 Test 下独立新目录。Catalog 仍传 FlowLab 根目录，默认清单为 Results/UI09/Imports/morning.json，清单不授权证据。测试可替换 collect 函数注入独立数据。

## 保存与恢复

每次读取重新发现目录与作业，合并用户新建项、修改和历史。若已编辑动作的证据或依赖发生变化，后台按原片、骨骼、实机、报告分别从拍摄、识别、实机、交付起复验，记录历史并增加 revision。旧链接按文件标识、长度和修改时间复查。历史保留当时的证据索引，原件丢失或替换时显示缺失，不复制大文件。

写入在本机文件锁内核对 revision，先写临时文件、同步至磁盘后原子替换 `state.json`，再更新备用副本 `state.bak.json`。主记录损坏时读取校验通过的备用副本并提示，两份都无法读取时返回 503 并停止写入。接口测试用 `FlowHMR/runtime/python.exe -B -X utf8 Project/Next/UI09/Code/test_backend.py`，脚本自建隔离目录。
