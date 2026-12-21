"""Assemble the local-only Outlast result and assert its end-to-end timing."""
from courtyard_delivery import *
from urllib.parse import unquote
from fractions import Fraction
import re
def report():
 src0=read(E/'source.json');v=read(E/'Assessment.json')
 m=read(E/'Courtyard-proof.json');s=read(E/'Courtyard-sync.json')
 p=read(E/'rig-readback.json');b=read(E/'Courtyard-blender.json')
 current=v['current'];previous=v['before'];first=read(E/'Initial/Assessment.json')['current'];sp=v['screen']['0.08'];clip=read(E/'scenes-tracking.json')
 anno=read(E/'marks.json');tempo=read(E/'realtime.json');rig=v['kinematic']
 sn=read(T/'summary.json')
 exposure=read(T/'exposure.json')if (T/'exposure.json').exists()else {}
 def clock(f):return f'{int(f//1800):02d}:{int(f//30%60):02d}'
 lines=['# 《逃生：试炼》单机位手部动捕','',
 '[43 秒动作摘录](Clips/Outlast-43s.mp4)　·　[3 分 30 秒完整对比](Clips/Courtyard-Compare.mp4)　·　[同步审片](Review.html)　·　[UE 1440p 单画面](Clips/Courtyard-UE.mp4)　·　[独立运行](02_UE.cmd)','',
 '左侧是原片时间轴，右侧是本机打包的 UE 5.9 独立场景。只重建第一人称的手和前臂，场景中没有药瓶、门、钥匙等原游戏道具。所有动作由单目 RGB 自动识别、补全并转到固定手模。没有手工安排姿势、关键帧或接触时刻。实测中左手抓木板时手指偏直，夜视开门和快速跑动仍会漏手。','',
 '对比视频每边为 1920 × 1080，状态栏另占 120 像素，录制按每秒 30 帧的原片时间轴同步，无音轨。视口以固定步长离屏采集。常规计时回放另外运行。视频包含原游戏的恐怖及血迹画面。','',
 '![左侧原片与右侧 UE 实机倒药动作](Preview.jpg)','',
 '## 动作定位','',
 '建议先看[第 6.5 秒翻越木板](Review.html#clip=0&frame=195)、[拉开关](Review.html#clip=0&frame=3419)、[转钥匙](Review.html#clip=0&frame=3697)和[双手用药](Review.html#clip=0&frame=5175)。前两处可以对比手指抓握，后两处可以看转腕及双手入画。','',
 '快速跑动 [03:02.5](Review.html#clip=0&frame=5475) 有漏手，[03:23.5](Review.html#clip=0&frame=6105) 多推算了一只手。手部仅在少量时刻同时可辨认。不要把无手时刻相符的数量加进抓握成绩。','',
 '原片中的空档较多。打开审片页后可按动作跳转、循环当前段，按 K 查看关节，F 切换四分之一速度，U 跳至手数不符处，I 跳至推算片段，左右方向键逐帧看。橙色虚线表示估算的手势。','',
 '下表列出事先按原片操作选的摘录窗口，保留其中的漏检和空帧。整部影片没有删掉任何中间段。输出帧数只反映软件给出轨迹的时长。','',
 '| 完整片时间 | 操作 | 区间帧数 | 至少一手有轨迹 | 双手都有轨迹 |','|---|---|---:|---:|---:|']
 for a in clip:
  lines.append(f"| [{clock(a['a'])}–{clock(a['b'])}](Review.html#clip=0&frame={a['a']}) | {a['title']} | {a['frames']} | {a['any']} | {a['both']} |")
 lines+=['','## 能看见手时，软件跟上了多少','',
 '每秒从原片抽一帧，第一点是第 0.5 秒。先独立记录玩家手数，再运行推理。看不清的边缘、无法确认的模糊瞬间记为 X。背景人物、人体模型和只露出的道具不计。','',
 f"共 210 个抽查点，{current['visible']} 个确定有手，{current['empty']} 个确定无手，{current['excluded']} 个无法判断。相邻抽查点可能属于同一次操作。",'',
 '| 统计 | 基础轨迹 | 8.1 初测 | 8.2 近景版 |','|---|---:|---:|---:|']
 for title,k,n in [('有手时至少给出一条手部轨迹','atLeast','visible'),('有手时数量相符','matched','visible'),('双手时数量相符','correctBoth','both'),('有手时少报','lessVisible','visible'),('有手时多报','moreVisible','visible'),('原片无手时误报','falseOnEmpty','empty')]:
  lines.append(f"| {title} | {previous[k]}/{previous[n]} | {first[k]}/{first[n]} | {current[k]}/{current[n]} |")
 lines+=['', '基础轨迹取自同一次计算，尚未做边缘补查、额外纹理跟踪和游戏手模校准。三列使用同一段输入。手数相符不足以证明左右手、位置和手指动作都正确。','',
 f"另在原画上标记 {sp['points']} 个粗略位置。要求同一只 UE 手至少三个画内关节落在目标周围，半径取画面对角线的 8%，每个位置只匹配一只手。共匹配 {sp['hits']} 个位置，其中 {sp['inferred']} 个依赖推算。手数和位置同时符合 {sp['framesBothCriteria']}/{sp['sourcePositives']}。仅作画面位置核查，没有原游戏骨骼真值，无法给出指尖三维还原率。",'',
 f"全部 6,300 帧中，有手部轨迹 {current['validFrames']:,} 帧，双手轨迹 {current['bothFrames']:,} 帧。左手当帧检出 {current['obs'][0]:,} 帧，推算 {current['estimated'][0]:,} 帧。右手当帧检出 {current['obs'][1]:,} 帧，推算 {current['estimated'][1]:,} 帧。未跟踪可能源于真实出画、遮挡或者检测失败。",'',
 '查看[手数逐点表](Checks/counts.csv)、[位置检查](Checks/positions.csv)、[逐指证据](Cases/Courtyard/finger_evidence.csv)、[急转复查](Cases/Courtyard/joint_changes.csv)和[摘录对应帧](Checks/excerpt.csv)。','',
 '## 动画与文件核验','',
 f"- UE 实机画面中，{current['validFrames']:,} 帧有手部轨迹，{6300-current['validFrames']:,} 帧没有，实测结果和回放开关逐帧相符。[画面核查](Checks/display.json)只验证播放同步。",
 f"- 每帧局部指节最大转角从 8.1 的 {read(E/'Initial/Assessment.json')['kinematic']['degrees']['peak']:.1f}° 降至 {rig['degrees']['peak']:.1f}°。两个版本保留的运动区间有差异。转角上限是观测值，不能等同于握持准确度。",
 f"- 手指局部转角或指尖速度达到复查条件的帧间变化共 {rig['flagged']} 次。原片的快速动作也会触发提示。固定手模的指骨长度最大变化为 {v['peakPhalanxSpanMm']:.5f} 毫米。",
 f"- 网格抽检覆盖不同手指、手指与掌腕及两手间的交叠。整数帧查到 {v['jointOverlap'][0]['hitFrames']} 帧，帧间每个固定偏移单独计数，最大为 {max(t['hitFrames']for t in v['jointOverlap'][1:])}。没有覆盖所有可能的表面接触，也没有检验道具穿插。",
 f"- Blender 原生动画和 FBX 重新导入后对比了 {len(b['samples'])} 帧、{b['bones']} 根骨骼，骨骼位置最大差异 {b['maxMm']:.4f} 毫米。",
 f"- UE 实机读回 {m['pose']['frames']:,} 帧，{m['pose']['bones']} 根骨骼，角色关节对比求解数据最大差异 {p['peakJointDifferenceMm']:.5f} 毫米。这只说明回放与导出数据是否一致。",
 f"- 原片、对比视频和 UE 单画面已经逐帧回读，核查了 {s['total']:,} 帧。两边分别和来源缩略图对比。独立程序另用正常时间播放了 210 秒。导出帧率不代表实时渲染性能。",'',
 '[同步核查](Checks/Courtyard-sync.json)　·　[UE 逐帧记录](Checks/Courtyard-proof.json)　·　[正常播放](Checks/realtime.json)　·　[重导验证](Checks/Courtyard-blender.json)　·　[测量报告](Checks/Assessment.json)','',
 '## 本机使用','',
 '近景版单独保留，未替换原来的软件入口。双击 04_AutoHands_Near.cmd 可以选择普通第一人称游戏视频，结果另存到本机 AutoHands8 下的 UserRuns。新入口已用本片五秒钟的原始素材做过独立测试，见[重跑记录](Checks/cli-smoke.json)。脚本附有[本机代码快照](AutoHands82-Scripts.zip)，需要现有的 AutoHands 运行环境、模型、Blender 和 UE 资源。独立播放器使用随附的 Windows 文件夹即可。','',
 '独立场景在 /Game/Watch/L_Ego。双击 02_UE.cmd 打开。空格播放或暂停，左右方向键逐帧，Shift 加方向键跳五秒，F 慢放，H 开关信息，R 重播，Esc 退出。','',
 '[Blender 工程](Cases/Courtyard/Courtyard.blend)　·　[FBX 动画](Cases/Courtyard/Courtyard.fbx)　·　[本机按原帧率打开 FBX](03_OpenFBX.cmd)　·　[UE 骨骼流](Cases/Courtyard/Courtyard.ahp)','',
 f"输入取自 Danish Craft 的 [The Outlast Trials Program 1 Gameplay]({src0['source']})，文件 {src0['original']}，截取 02:10 至 05:40。归档标注 [CC BY 4.0]({src0['license']})。作者及游戏权利归各自权利人。为本机动捕研究做了截取、无声恒帧率转码、左右组合及状态标注。只对识别副本自动提亮，左侧保留原录制亮度。",'',
 r'本机输入位于 C:\FlowLab\Hands\AutoHands8\Data\Courtyard.mp4。使用 AutoHands 8.1 游戏分支、精度优先和自动估算视角。按原项目环境重新处理时可在 AutoHands8 目录运行下方命令。','',
 '```powershell',r'.\RunCLI.cmd ".\Data\Courtyard.mp4" --profile game','```','']
 if receipt.name=='Courtyard-field.json':
  initial=read(E/'Initial/Assessment.json');x=initial['current'];y=initial['screen']['0.08']
  lines=[l.replace('Cases/Courtyard/','Cases/Foreground/').replace('使用 AutoHands 8.1 游戏分支','使用 AutoHands 8.2 近景预览分支').replace('RunCLI.cmd','RunNear.cmd') for l in lines]
  insertion=next(i for i,l in enumerate(lines)if l.startswith('基础轨迹取自'))+1
  lines[insertion:insertion]=['','### 初测与近景版','',
   f"8.1 首次处理时粗略位置命中 {y['hits']}/{y['points']}。检查了漏检与背景误报后，在相同识别数据上重新运行近景软件分支。审片页的初测列指 8.1。近景版使用了这次测试反馈，不属于新一轮盲测。",'',
   '近景版通过估计的距离和画面大小筛除背景小手，恢复有连续画面支持的短动作，减少靠近边缘时只靠背景运动推出的手势，并在骨架拟合时限制指节突变。这些规则对整段视频统一执行，没有使用按时间指定的手、指节或姿势。快速进出画面时仍会漏掉动作。','',
   '[在 UE 中播放 8.1 初测动作](Cases/Courtyard/Play.cmd)　·　[初测逐点表](Checks/Initial/counts.csv)　·　[近景版自动处理记录](Cases/Foreground/field-decisions.json)　·　[复测程序](04_AutoHands_Near.cmd)','']
 (D/'实测说明.md').write_text('\n'.join(lines),encoding='utf8')
 print('DOCUMENT OK',flush=True)
def verify():
 w=work();job=read(receipt);app=read(E/'realtime.json')
 verify_files=['Windows/NightShift.exe','01_Review.cmd','02_UE.cmd','03_OpenFBX.cmd','Preview.jpg','Review.html','实测说明.md','Checks/UI.json','Checks/Courtyard-blender.json','Checks/Courtyard-proof.json','Checks/Assessment.json','Checks/Courtyard-viewport.json','Checks/excerpt-check.json','Checks/preview.json','Checks/realtime.json','Checks/rig-readback.json','Cases/Courtyard/Courtyard.blend','Cases/Courtyard/Courtyard.fbx','Cases/Courtyard/UE-pose.bin']
 for path in verify_files:assert (D/path.replace('Cases/Courtyard/','Cases/'+T.name+'/')).stat().st_size>12,path
 assert app['stream']==job['stream']==sha(Windows/'NightShift/Content/Takes/Courtyard.ahp')
 assert app['exitCode']==0 and app['exe']==sha(PLAYER)
 assert len(list((Windows/'NightShift/Content/Takes').glob('*.ahp')))==1
 checks=read(E/'Assessment.json')
 media=[]
 for name,frames,width,height in [('Courtyard-Compare',6300,3840,1200),('Courtyard-UE',6300,2560,1440),('Outlast-43s',1290,3840,1200)]:
  file=C/(name+'.mp4');m=probe(file)
  assert int(m['nb_frames'])==frames and m['codec_name']=='h264'and (m['width'],m['height'])==(width,height)
  assert Fraction(m['avg_frame_rate'])==30 and float(m['duration'])==frames/30.
  media.append(dict(name=name,bytes=file.stat().st_size,metadata=m,sha256=sha(file)))
 rep=read(E/'excerpt-check.json')
 assert rep['sourceHash']==media[0]['sha256']and rep['highlightsHash']==media[2]['sha256']and rep['samples']==1290
 q=read(E/'Courtyard-sync.json')
 assert q['fullDecode'] and q['total']==6300 and not q['blackFrames']and max(q['maxMeanAbsoluteLumaDelta'])<6.
 ui=read(E/'UI.json')
 assert len(ui['cases'])==1 and not ui['errors'] and ui['cases'][0]['loop']and len(ui['sizes'])>=7
 assert max(t[1]-t[0]for t in ui['sizes'])<=0
 b=read(E/'Courtyard-blender.json');assert len(b['samples'])==31 and b['sourceFps']==30 and b['bones']==66 and b['maxMm']<.02
 md=(D/'实测说明.md').read_text(encoding='utf8')
 for l in re.findall(r'\]\(([^)]+)\)',md):
  if '://' not in l:assert (D/unquote(l.partition('#')[0])).is_file(),l
 data=json.loads((D/'Review.html').read_text(encoding='utf8').split('id="dataset">',1)[1].split('</script>',1)[0])
 assert len(data)==1
 validate_tables(T,data[0],6300)
 for n in ['file','clean','csv']:assert (D/data[0][n]).is_file()
 assert sha(T/'UE-pose.bin')==read(E/'rig-readback.json')['poseStream']
 store(E/'Release.json',dict(time=stamp(),motion=job,app=app['exe'],count=checks['current'],position=checks['screen']['0.08'],media=media,notes='Single-camera PC recording. Full original time base, no pose key edits. No original object meshes.'))
 print('RELEASE PASSED',flush=True)
if __name__=='__main__':report();verify()
