from dual import *
from jinja2 import Environment,FileSystemLoader,StrictUndefined
from types import SimpleNamespace as Row
hands=load(E/'hands.json')
space=load(E/'spatial.json')
names={'Rifle':'步枪','Pistol':'手枪','Free':'空手','actions':'换弹合计','all':'全部'}
methods={'A':'主机 RGB','D':'主机 RGB ＋ 全关节深度','B':'仅副机手部','Wall':'双机墙码','Motion':'双机墙码 ＋ 位姿','Full':'双机墙码 ＋ 位姿 ＋ 全关节深度'}
camera={'First':'沿用开头位姿','base-Wall':'单帧墙码','base-AR':'位姿 ＋ 全段固定配准','base-Corrected':'固定配准 ＋ 局部修正','base-Aligned':'位姿 ＋ 双页墙码动态纠偏','ideal-Aligned':'无位姿噪声对照','stress-Aligned':'高漂移对照','lag1':'位姿滞后 1 帧'}
def score(z):return f"{z['hits']:,} · {z['hits']*100/z['n']:.1f}%"
def fmt(x):return f'{x:.2f}'
def make():
 win=load(E/'Cup-quality.json')['windows'][0]
 stable=load(D/'Cases/Cup/tracked.json')
 windows=[]
 for name,x in [('相机坐标中的 RGB 轨迹',win['camera']),('RGB ＋ ARKit 房间坐标',win['rgb']),('再加全关节深度 R1',win['joint']),('掌部平移 R2',win['palm']),('掌部平移与降权 R3 · 回放版本',stable['0-400'])]:
  windows.append(Row(name=name,a=fmt(x['median']),b=fmt(x['p90']),c=fmt(x['max']),cls='pick'if 'R3'in name else ''))
 rows=[]
 for tag,label in camera.items():
  q=space['all'][tag]
  rows.append(Row(label=label,n=str(q['probe']['n'])+' / 360',p=fmt(q['origin']['median']),r=fmt(q['deg']['median']),z=fmt(q['probe']['median']),p90=fmt(q['probe']['p90']),cls='pick' if tag=='base-Aligned' else ''))
 table=[]
 for tag,label in methods.items():
  table.append(Row(label=label,r=hands['Rifle'][tag]['hits'],p=hands['Pistol'][tag]['hits'],f=hands['Free'][tag]['hits'],z=score(hands['actions'][tag]),all=score(hands['all'][tag]),cls='pick' if tag=='Motion'else ''))
 clips=dict(
 Cup=dict(poster='Cup700',marks=[[0,'从头播放'],[2.67,'平移手机'],[5.84,'靠近边缘'],[16.08,'张开手掌'],[18.35,'握拳'],[23.35,'手势变化'],[31.71,'拿起水瓶'],[34.71,'手指遮挡']],tip='第二条 · 同一次实拍。先看开头手放在电脑上的区间，再看握拳和拿起透明水瓶。右下角显示实际使用的深度来源。'),
 Phone=dict(poster='Phone195',marks=[[0,'从头播放'],[1.07,'手背'],[2.32,'缺失'],[3.96,'翻掌'],[5.65,'主体切换']],tip='第一条 · 第 268 帧起主体关联中断，停止连接后面另一双手，视频仍保留原时长。'),
 Pose=dict(poster='Pose0',marks=[[0,'从头播放'],[2.2,'手枪'],[4.2,'空手'],[10.4,'步枪慢放'],[17.5,'手枪慢放'],[25.2,'空手慢放']],tip='UE 模拟 · 上排为两路原片，下排左侧仅墙码，右侧再加模拟 ARKit 位姿。前 6 秒原速，之后四分之一速。'),
 UE=dict(poster='UE0',marks=[[0,'从头播放'],[2.2,'手枪'],[4.2,'空手'],[10.4,'步枪慢放'],[21.02,'手枪退步帧'],[25.2,'空手慢放']],tip='UE 模拟 · 下排左侧主机单路，右侧是双机、位姿与第一版全关节深度约束。主动保留失败片段。'))
 d=np.load(J/'Cup-quality.npz');mask=d['valid'][:400];r=np.load(D/'Cases/Cup/tracked.npz')
 series=[d['worldRGB'][:400],r['world_m'][:400,0][:,[0,5,9,13,17]].mean(1)*100]
 vals=[10*np.linalg.norm(x-np.median(x[mask],axis=0),axis=1)for x in series]
 chart=[[round(d['t'][i],5),*[round(x[i],4)if mask[i]else None for x in vals]]for i in range(400)]
 ctx=dict(hands=table,windows=windows,clips=clips,camera=rows,chart=chart)
 env=Environment(loader=FileSystemLoader(S),autoescape=True,undefined=StrictUndefined)
 (D/'Review.html').write_text('\n'.join(env.get_template(name).render(**ctx)for name in ('review.html','end.html')),encoding='utf8')
def report():
 yield """# Head03 · iPhone 17 Pro Max 动捕研究与实拍验证

2026-12-22 · FlowLab · 独立 UE 5.9 研究 · 主线未集成

[图文审片](Review.html) · [水瓶与手势](Clips/Cup.mp4) · [翻掌与切换](Clips/Phone.mp4) · [双机位姿对照](Clips/Pose.mp4) · [首轮全传感器](Clips/UE.mp4) · [A4 墙码](Wall-A4.pdf)

**建议**　保留 ARKit 位姿和墙面尺度参照，LiDAR 用于受控的整手位置修正与异常检查。遮挡时优先保留相机几何与 RGB 指形。两份真实手机样本已实际进入算法和 UE 游戏回读。没有实拍副机或手指三维真值，不能用模拟精度描述真人。

## 1. 实拍输入、时间与主体

两条记录来自提供的 Stray Scanner ZIP。第一条 415 帧、8.520 秒，第二条 1,182 帧、39.399 秒。两条都是 1920 × 1440 HEVC，每帧都有 256 × 192 的 16 位毫米深度、0–2 置信图和位姿行。两条 MP4 的编辑列表各隐藏一帧。按原始码流重新封装，解码后再以逐帧像素完全相同的顺序缓存做正逆检测，避开可变时间戳反向寻帧错误。模型内部用顺序缓存的名义采样节奏，显示与位置滤波按 odometry 时间处理，不能假设简单等间隔。视频和传感器的相对时戳最大差约 103 / 33 ms，不按视频时长强行缩放位置。

每帧读取镜头内参。FAH 前端使用每段中位视野，求解器用逐帧内参重算视线。直接使用光学坐标到世界的四元数，未重复翻转。世界原点在每次拍摄中独立。IMU 读到 845 与 3,928 条，第一条有一次时间顺序倒置，按时间排序。陀螺角速度大小与位姿变化率的相关系数约 0.999 和 0.996。加速度原值模长接近 1，本次不据此假设单位或二次积分。测量不是独立真值。

背景检查在图像上半部按约 0.10 秒间隔跟踪自然特征，按前后光流与深度置信度筛选。两段共 10,829 和 60,689 个点对，原始位移中位数 14.30 / 7.02 px，按测得位姿与深度投影后的残差中位数 0.59 / 0.39 px。背景里可能有移动物体；这是数据一致性检查。

按开头近景证据选择左手。第一条原始左手候选不断，但换人后空间位置突变，保留 0–110、118–267 帧共 261 帧；第 268 帧后不再关联。第二条 171–180 帧位于边缘，被标记为无输出；余下 1,172 帧保留。当帧深度 / 邻帧深度 / 仅 RGB 为第一条 177 / 41 / 43，第二条 836 / 66 / 270。连续性门限在这两条样本上调试过，不能视为已解决任意换人。

## 2. 真人静止区间

第二条前 400 帧是按拍摄安排选的近似静止窗口。手机离开头位置最远 26.15 cm。对 390 个共有有效帧，取腕部与四个非拇指掌指关节的平均位置，统计到各自三维中位中心的距离。

| 方案 | 中位 mm | P90 mm | 最大 mm |
|---|---:|---:|---:|
| RGB 相机坐标 | 90.62 | 235.05 | 277.60 |
| RGB 转 ARKit 世界坐标 | 7.46 | 16.38 | 19.18 |
| R1 各关节深度 | 4.49 | 8.56 | 15.64 |
| R2 掌部平移 | 2.81 | 5.83 | 11.88 |
| R3 连续降权，实际导出 | 3.83 | 13.76 | 19.71 |

R1 用关节附近的可信表面深度加固定的表面到骨点近似距离，做稳健轴向约束。R2 只平移手掌，静止结果更好，但深度失效时修正量突变。R3 按掌面朝向、伸展程度和邻域一致性连续降权，使用前后各至多 0.18 秒和 12 帧的离线滤波。所有骨点平移量相同，因此不改变相对指形。在第二条连续有效帧上，R2 最大帧间变化 56.60 mm，R3 为 27.32 mm；第一条为 58.32 → 16.12 mm。最大帧间变化也包含真实动作。R3 静止段 P90 高于 R2，未宣称全面优于其余版本。握瓶时画面看不到指腹，尚无接触约束。

## 3. UE 代理数据与真值

主机 74°、1920 × 1440，副机 86°、2560 × 1440。副机相对主机初始位置左 73、前 10、上 18 cm。镜头参数已知，分次采同一确定性轨迹，逐帧核验 89 骨一致。每秒 60 帧。墙面两个 A4 平面，左 31/32，右 33/34。单码外边长 11 cm，垂直间距 14 cm，横向 70 cm。双页面积覆盖足够时用 PnP 定墙面与模拟跟踪原点的关系，并对低频漂移做局部修正。单页或短时不见码时依靠模拟位姿传播。本实验使用完整时间轴，结果不是实时性能测量。

主机同位捕捉 512 × 384 的 UE 场景前表面深度，降采样到 256 × 192，加入边缘混合、20 cm 近限、3 mm 偏移、约 6 mm 量级相关噪声、随机失效 4%。高噪声另测 12 mm 偏移、18 mm 量级噪声、18% 随机失效和滞后两帧。模拟 ARKit 由实际游戏相机轨迹施加未知坐标原点与扰动构成。主档尺度偏 0.5%，抖动 2 mm、0.15°，末端漂移 8 mm、0.6°；压力档分别为 2%、7 mm、0.5°、35 mm、2.5°。不是实机噪声拟合或苹果算法还原，真人深度高置信像素约 52%，代理明显更乐观。

| 相机试验 | 输出帧 | 光心中位 mm | 朝向中位 ° | 操作区中位 / P90 mm |
|---|---:|---:|---:|---:|"""
 for tag,label in camera.items():
  q=space['all'][tag]
  yield f"| {label} | {q['probe']['n']} / 360 | {q['origin']['median']:.2f} | {q['deg']['median']:.3f} | {q['probe']['median']:.2f} / {q['probe']['p90']:.2f} |"
 yield """
操作区为主机光轴前方 50 cm 的中心及上下左右偏移 10 cm 的四点，计算每帧 RMS 后取有效帧分位数。该误差衡量双机配准。全局配准受单页估计影响，手枪光心误差中位 34.60 mm，改用两页强约束与时间局部修正后降到 2.82 mm。此组已用于调试。

## 4. 手部精度与失败

手部同帧同侧相对手腕的指尖误差严格小于 20 mm 计达标，缺失计失败。末节方向与静态手模长度估算指尖。墙码单独失效时退回同算法 A。B 单独手型在 B 求解后用测得的位姿变换到 A 做比较。UE 实际回读使用每个方案所有有效单手帧统计腕误差与屈伸。状态顺序为检出 / 推算 / 缺失。

| 动作 | 方法 | 指尖 | 受挡命中 | 腕中位 / P90 mm | 屈伸 MAE ° | 状态 | 十指同时达标帧 |
|---|---|---|---:|---:|---:|---|---:|"""
 for k,title in names.items():
  for tag,label in methods.items():
   d=hands[k][tag];g=d['groups']['occ'];w=d['wristMm']
   yield f"| {title} | {label} | {score(d)} | {g['after']} / {g['n']} | {w['median']:.2f} / {w['p90']:.2f} | {d['angle']:.2f} | {' / '.join(map(str,d['states']))} | {d['all10']} |"
 yield """
两条换弹中，主机到双机加位姿从 792 增至 1,356 个指尖达标，新增 672 个，丢失 108 个；其中 777 个主机道具受挡点从 94 提升至 193，原来清楚组新增 396、丢失 56。再加全关节深度后 1,290 个达标。位姿组和全约束组共有 504 个有效手帧，腕中位由 10.34 升至 14.19 mm，屈伸 MAE 由 17.39° 升至 18.72°。步枪右食指位姿组 0 / 132。不能把相机定位精度代入手指精度。R3 离线复算维持相对指形，单机空手腕中位 12.77 → 9.23 mm，步枪 17.74 → 18.89 mm，手枪 16.13 → 18.98 mm。有道具时仍需改进。

## 5. 文件与复核

[第二条 21 点轨迹](Cases/Cup/tracked.csv) · [第一条 21 点轨迹](Cases/Phone/tracked.csv) · [相机数据](Checks/spatial.json) · [全部 UE 评分](Checks/hands.json) · [逐手结果](Checks/hand-frames.csv) · [新版平移复算](Checks/rigid-UE.json) · [打印墙码](Wall-A4.pdf)

同目录 tracked.npz 中的 camera_m 和 world_m 按米保存，索引依次为原始帧、左/右、腕与拇食中环小各四点、xyz。valid 控制有效性，depth_state 0/1/2 表示仅 RGB / 邻帧深度 / 当帧深度；无输出另看 valid。两次 ARKit 起始位置不同。

方法参阅 [iPhone 17 Pro Max 技术规格](https://support.apple.com/zh-cn/125091)、[Apple 场景深度](https://developer.apple.com/documentation/arkit/ardepthdata)、[ARKit 运动追踪](https://developer.apple.com/documentation/arkit/understanding-world-tracking)、[Stray Scanner 文件约定](https://github.com/strayrobots/scanner/blob/main/docs/format.md) 与 [位姿编码器](https://github.com/strayrobots/scanner/blob/main/StrayScanner/Helpers/OdometryEncoder.swift)。本机实验版，未发布。"""
if __name__=='__main__':
 make()
 import zipfile
 (D/'Report.md').write_text('\n'.join(report()).replace('；','。'),encoding='utf8')
 with zipfile.ZipFile(D/'HandTracks.zip','w',compression=zipfile.ZIP_DEFLATED)as z:
  for k in ['Cup','Phone']:
   for file in ['tracked.csv','tracked.npz','tracked.json']:z.write(D/'Cases'/k/file,k+'/'+file)
  z.writestr('README.txt','Cup = 第二条 68e093496d，Phone = 第一条 9b17477c12。时间单位秒，位置单位米。腕为 0，拇食中环小每指四点。相机坐标右下前为正，世界坐标为各自 ARKit 会话坐标。valid 标记有无输出，depth_state 的 0/1/2 分别为仅 RGB、邻帧深度、当帧深度。无输出用 NaN 或空白。')

