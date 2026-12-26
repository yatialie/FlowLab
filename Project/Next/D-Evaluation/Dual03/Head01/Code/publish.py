"""Generate the research report from the locked metrics and real in-engine images."""
from dual import *
from jinja2 import Environment,FileSystemLoader,StrictUndefined
from types import SimpleNamespace as Row
spatial=load(E/'spatial.json')
h=load(E/'hands.json')
sens=load(E/'sensitivity.json')
rows=[('static','沿用首帧'),('one','头戴中央单码'),('cap','只读头戴折板'),('wall','只读环境标记'),('direct','两组互补，直接定位'),('hybrid','两组互补，含短时插值')]
modes=[('A','主机 A'),('B','副机 B'),('Static','双机，沿用首帧'),('Dynamic','双机，逐帧更新')]
def f(z):return f'{z:.2f}'
def pose_rows():
 for key,label in rows:
  v=spatial['3840']['all'][key]
  yield Row(name=label,cls='pick' if key=='hybrid' else '',n=v['directOrInterpolated'],ok=v['within10'],origin=f(v['origin']['median']),angle=f(v['angle']['median']),probe=f(v['probe']['median']),p90=f(v['probe']['p90']))
def hand_rows():
 for key,label in modes:
  x=h['actions'][key];t=h['Turn'][key]
  yield Row(name=label,cls='pick' if key=='Dynamic' else '',rifle=h['Rifle'][key]['hits'],pistol=h['Pistol'][key]['hits'],total=f"{x['hits']:,} · {x['percent']:.1f}%",occ=x['groups']['occ']['after'],turn=f"{t['hits']:,} · {t['percent']:.1f}%")
def web():
 env=Environment(loader=FileSystemLoader(S),undefined=StrictUndefined,autoescape=True)
 doc='\n'.join(env.get_template(t).render(poses=list(pose_rows()),hands=list(hand_rows()))for t in ('Report.html','End.html'))
 (D/'Review.html').write_text(doc,encoding='utf8')
 for cam,name,vf in [('A','Room','scale=1280:720'),('B','Crown','crop=960:540:1940:740,scale=1280:720')]:
  run(['ffmpeg','-v','error','-y','-i',B/('Setup-'+cam)/'000000.jpg','-vf',vf,'-q:v','2',D/'Proof'/(name+'.jpg')])
def record():
 yield """# 头戴主机与固定副机的自动空间标定

FlowLab · Dual03 / Head01 · 2026-12-21 至 22 · UE 5.9 独立研究

[图文审片](Review.html) · [动态标定演示](Clips/Spatial.mp4) · [4K 手部四格片](Clips/Hands.mp4) · [逐帧相机记录](Checks/camera-3840.csv) · [逐手评分](Checks/hand-frames.csv)

**结论**　相机安装关系可以在开拍时自动求出，拍摄过程中需要逐帧追踪。推荐固定副机看头戴相机上的三面标记，头戴主机看环境中的固定标记。动作段不要求两机同时看同一块板。只有两段任意无标记录像、没有镜头参数或时间关系的情形未验证。

## 1　场景与自动标定

独立 NightShift 场景，UE 游戏模式分别录制同一确定性动作。主机 A 绕模拟颈部支点平移、转头、点头和侧倾。B 在 A 初始左侧 50 cm、前方 100 cm，瞄向前方 50 cm 操作中心。两台均 3840 × 2160，水平视野 110°，无畸变，60 Hz。K 来自镜头规格，f = 1344.40 px。码检测以像素中心 (1919.5,1079.5) 建模，手部前端沿用 (1920,1080)。固定照明，未使用运动模糊。关节、道具与游戏相机真值只供制作原片、审片和评分。

环境板 W 用 DICT_4X4_50 的 ID 0–7，单码边长 110 mm，中心按横向 −63、0、63 cm，纵向 −31、0、31 cm 排列，中央空出。头戴 H 用 ID 20–22，三面各一枚 64 mm 码。中间到折线 41.8 mm，两翼向后 48°，侧码中心距折线 41.8 mm。需知道板内尺度、朝向和相对坐标，安装位姿未提供给算法。模型复核可查 [安装前主机视图](Proof/Room.jpg) 和 [支架近景](Proof/Crown.jpg)。

用 36 对独立静止板姿做初始化，4K 下 33 对被采用。每边至少识别两码，环境目标需要足够跨度，4K 重投影 RMS 上限 2.4 像素，缩小到 1080p 后为 1.6 像素。主机观测 U 为环境到 A，副机观测 V 为支架到 B。设未知 X 为 A 到支架，Y 为环境到 B，联合求解 V X = Y U⁻¹，得到两项恒定变换。程序以机器人世界与手眼标定初始化，利用各帧 U 和副机角点稳健优化。独立动作帧用 V(t) X 或 Y U(t)⁻¹ 得到当时 A 到 B 的相机关系。双路位置相差超过 20 mm 或旋转差超过 3° 就拒绝该帧。均可信时优先分布更宽的环境目标。失去一边时使用另一边，输出来源。双路均失时仅允许不超过 4 帧、有双侧时间端点、端点差不大于 35 mm 和 10° 的离线线性平移与球面旋转插值。冲突不插值。其余原位保留主机单路输出。阈值仅用于本次探索。

方法参考 [OpenCV 标记板](https://docs.opencv.org/4.13.0/db/da9/tutorial_aruco_board_detection.html) 与 [几何标定与三维重建](https://docs.opencv.org/4.13.0/d9/d0c/group__calib3d.html)。先标安装偏差，再按帧求实时关系。测试并未实现实时处理，初始化图片的不同姿态不代表用户可在 36 帧时长内完成准备。

## 2　空间追踪

步枪 132 帧和手枪 120 帧用新的头部运动重拍两条既有研发动作。压力段 228 帧复用步枪姿势往返播放，改变相机轨迹并在 UE 中关闭指定标记网格模拟失效。三段合计 480 帧、8 秒。主机最大偏移依次为 7.48 / 9.68 / 18.52 cm，最大旋转为 17.30° / 23.69° / 63.48°，峰值角速度为 56.4 / 119.9 / 204.4°/秒。副机光心和朝向逐帧回读恒定。

光心误差和朝向误差均在固定 B 坐标系下比较。取 A 前方 50 cm 中心及上下左右各偏 10 cm 的五个点，比较三维坐标，先取每帧均方根再汇总。最后一列的 10 mm 是对本次实验的描述性门槛。误差只计有解帧，覆盖率保留全片。固定首帧在动态方案也有解的同一批 454 帧上，操作区误差中位数为 170.98 mm，动态为 2.78 mm。

| 追踪 | 有解 / 480 | 光心中位 mm | 旋转中位 ° | 操作区中位 / P90 / 峰值 mm | <10 mm / 480 |
|---|---:|---:|---:|---:|---:|"""
 for key,label in rows:
  v=spatial['3840']['all'][key]
  yield f"| {label} | {v['directOrInterpolated']} | {f(v['origin']['median'])} | {f(v['angle']['median'])} | {' / '.join(f(v['probe'][j]) for j in ('median','p90','max'))} | {v['within10']} |"
 yield """
单面与三面、环境单路对照共用完整的双路初始化，评分期间只取相应观测。4K 单码最坏朝向差 28.53°，三面为 3.97°，混合为 1.44°。混合方案中 316 帧双路一致，70 帧只用环境，63 帧只用头戴，5 帧插值，26 帧无相机解。两条换弹 250 帧直接、1 帧插值、1 帧退出，操作区中位 2.58 mm。压力段 199 帧直接、4 帧插值、25 帧退出，中位 3.15 mm。缩小到 1080p 并重标后，合计 455 / 480 有解，中位 7.47 mm，P90 为 8.64 mm。

压力段第 25–47 帧只用环境，第 68–93 帧只用头戴，第 106–109 帧短插值，第 179–196 帧双路均不可用，197 帧重新定位。200–204 帧虽重新开启了标记但仍然失效，205 帧恢复。另有手枪 86 帧与压力段 163、166 帧的冲突。帧号从 0 起。

## 3　对时、支架与重复初始化

- 对初始化已同步的三段，各注入 0、±1、±2、±4 帧偏移。在 ±8 帧搜索使两组标记独立估计的五点空间距离中位数最小的偏移，要求至少 15 个可用帧对。21 次整帧偏移的残差中位数、P90、最大均为零，重用原三段，未验亚帧、硬件漂移和长时间不动。另将位姿流错用前后各 1 帧，可比较 451 帧，误差中位数增至 12.26 / 12.81 mm。此为位姿错帧，未把手部视频整体错帧重跑。
- 额外离线改变头戴安装变换，副机一侧仅凭头戴标记时，正确安装、偏移 10 mm、偏转 2°、偏转 5° 的空间中位数分别为 5.57、11.87、19.00、45.01 mm。319 个双源可比帧分别拒绝 3、11、4、319 个。轻微漂移可能躲过检查，还需专门的持续偏差检测。
- 从 33 对可用初始化姿态中分别随机抽 8、16、24 对，每档抽 20 次，重估安装关系。在普通换弹上环境单路的各次空间中位数再取中位，分别为 5.23、3.52、3.16 mm，全部 33 对一次为 2.53 mm。对应头戴单路 7.12、5.91、5.68、5.57 mm。此项不能确定真人最低帧数。见 [敏感性记录](Checks/sensitivity.json)、[各组统计](Checks/spatial.json)。

## 4　UE 手部复验

每路新片单独做 FAH 正逆向检测，长边 1920。固定 Dual02 同一求解器和 240 步设置，增加逐帧相机中心。A 解算不读取 B，B 先独立在 B 坐标里求解，再用图像标定结果变到 A 作比较，缺变换按缺失计。双机把 B 的点与射线变到当前 A 坐标，静态组沿用各段第一帧值，动态组逐帧更新。无解时撤掉 B 观测并用独立 A 的原样结果覆盖。手臂仅按同一固定前臂方向展示，不使用原动作，道具不参与还原。

各方案均在独立 UE -game 模式以 A 局部坐标、1920 × 1080 播放并回读，拼接前后隔离 12 / 2 帧。原参考手部由当帧主机实际视点转换到对应坐标。指尖扣同侧腕平移后误差严格小于 20 mm 计达标，模板末节延长估算末端，缺失计失败。道具遮挡按本轮主机位置重算射线，未排除身体或手指互遮。下表状态为当帧手候选 / 仅推算 / 无输出。腕部中位、P90 与屈伸 MAE 使用每行本方案有效输出。末列指十指同时达标的帧数。

| 片段 | 方案 | 指尖达标 | 主机受挡 | 腕中位 / P90 mm | 屈伸 ° | 状态 | 十指 |
|---|---|---:|---:|---:|---:|---:|---:|"""
 for k,label in [('Rifle','步枪'),('Pistol','手枪'),('actions','两条换弹'),('Turn','压力'),('all','合计')]:
  for key,name in modes:
   d=h[k][key];o=d['groups']['occ'];m=d['wristMm']
   yield f"| {label} | {name} | {d['hits']} / {d['n']} · {d['percent']:.1f}% | {o['after']} / {o['n']} | {m['median']:.2f} / {m['p90']:.2f} | {d['angle']:.2f} | {' / '.join(map(str,d['states']))} | {d['all10']} |"
 yield """
两条换弹共有 504 个有效 A 与动态双机手帧，腕中位 28.97 → 9.92 mm，屈伸 16.95° → 16.64°。全片增加 689 个达标、丢失 85 个。主机受挡 914 个中新增 330、丢失 21。主机画内未被道具遮挡 1,502 个中新增 352、丢失 62。主机出画 104 个中新增 7、丢失 2。加入压力段后，A 和动态双机共有 890 个有效手帧，腕中位 33.28 → 10.82 mm，指尖同分母 1,566 → 2,830 / 4,450。

**失败样例**　步枪右食指仅 2 / 132 帧达标。步枪第 38 帧左手完全出画且两机无该手候选，推算腕误差 484.7 mm。手枪第 0 帧两路定位一致但右腕偏差 370.9 mm，A 单独为 28.3 mm。压力第 185 帧回退 A，十指全未达标。回退帧共 26 个，全部 260 个指尖的达标判断与 A 一致。单帧有手候选不等于看到每根指尖。

## 5　建议与未验边界

先锁定支架、镜头、分辨率、防抖与裁切，复核板面尺度和朝向，选能同时拍到手和头部的固定副机。用共见闪光与解码时间戳对时，多方向慢转、点头、侧倾，另留姿态核验，首轮可试 24–36 对有效图片。开拍后保持环境标记可见能提高可靠性。若支架相对镜头滑动、外机移动或镜头设置改变，重新标定。仅移动整套头戴刚体可继续追踪。

本次只验证无真实传感器噪声的 UE 合成场景。没有第三台设备、真人、独立新动作、真实支架松动、接触真值、畸变、滚动快门或桌面集成。全无标记需另验带轨迹的设备，例如 [视觉惯性运动追踪](https://developers.google.com/ar/develop/fundamentals) 与 [相机和惯导联合标定](https://docs.openvins.com/gs-calibration)。下一步先做真人短拍与误配拒绝，保留失败区间。

[逐组与逐指结果](Checks/hands.json) · [回读核验](Checks/replayed.json) · [技术文件](../../Project/Next/D-Evaluation/Dual03/Head01/Code/) · [本机 UE 工程](../../Hands/LensLab_Head01/Stage/NightShift.uproject)
"""
if __name__=='__main__':
 web()
 text='\n'.join(record())
 (D/'Report.md').write_text(text,encoding='utf8')
 for target in ('Review.html','Proof/','Clips/','Checks/'):
  text=text.replace(']('+target,'](../../../../../Deliveries/NightShift-Head01/'+target)
 text=text.replace('](../../Project/Next/D-Evaluation/Dual03/Head01/Code/','](Code/').replace('](../../Hands/','](../../../../../Hands/')
 (S.parent/'Report.md').write_text(text,encoding='utf8')

