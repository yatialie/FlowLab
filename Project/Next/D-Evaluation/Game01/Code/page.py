"""Build an offline review. No application server or external data required."""
from library import *
def page(base):
    q=read(base/'results.json')
    html=(ROOT/'Code/review.html').read_text(encoding='utf8')
    js=(ROOT/'Code/review.js').read_text(encoding='utf8')
    text=html.replace('__GAME_DATA__',json.dumps(q,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')).replace('__GAME_SCRIPT__',js)
    (base/'Review.html').write_text(text,encoding='utf8')
    b=q['summary']['body'];h=q['summary']['hands']
    def pct(m):return '%d / %d · %.1f%%'%(m['score']['hit'],m['score']['total'],m['score']['percent'])
    def byname(k):return next(c for c in q['cases'] if c['id']==k)
    facts=['# 游戏动作测试库 · '+q['run'],'',
    '[逐帧审片](Review.html)　[完整同步视频](Game01.mp4)　[分项评分](cases.csv)　[逐帧表](frames.csv)　[疑点表](events.csv)　[机器可读结果](results.json)','',
    '原片和还原画面均为 UE 5.9 游戏进程中对 Manny 的定帧采集。两边各 1920 × 1080，固定每秒 30 帧。左侧为模板原动作，右侧为本机软件只读视频和视野设置后生成的动画。分段独立处理，推理未使用测试骨骼、物体运动或动作标签。','',
    '## 全身','',
    f"共 {b['cases']} 条，{b['frames']} 帧。按同帧、同侧相对骨盆的 15 个关节计算，小于 100 毫米的有 **{pct(b)}**。可用关节平均误差 {b['pose']['mean']:.1f} 毫米，骨盆路线误差中位数 {b['travel']['median']:.1f} 毫米。每段仅扣除首个共同输出帧的骨盆起点差，不做旋转、缩放或时间优化。",'',
    f"主体框直接检出 {b['status'][2]} 帧，跨帧推算 {b['status'][1]} 帧，无输出 {b['status'][0]} 帧。主体被检出不表示所有关节可见。支撑检测共找到 {b['support']} 个符合条件的单脚帧间隔，可比较 {b['slide']['n']} 个，触发脚部移动提醒 {b['slides']} 个。关节突跳涉及 {b['alerts']['spike']} 帧。",'',
    '## 第一人称','',
    f"共 {h['cases']} 条，{h['frames']} 帧。10 指按同帧、同侧、同一手指扣除腕部平移后严格小于 20 毫米计分，命中 **{pct(h)}**。可用手腕的误差中位数 {h['wrist']['median']:.1f} 毫米。按单手帧计，直接检出 {h['status'][2]}，跨帧推算 {h['status'][1]}，无输出 {h['status'][0]}。",'',
    '视野为 110°，静态道具由原动作挂点驱动，弹匣无独立轨迹。还原侧只恢复手臂和手指。末节方向和静态网格长度用于估算指尖。与以往换弹测试的分辨率、采样率、场景及重定向路径不同，不直接计算相对提升。','',
    '## 分动作结果','',
    '| 动作 | 帧数 | 命中 / 总点数 | 有效点平均误差 | 路线或手腕中位误差 | 无输出 | 提醒帧 |',
    '|---|---:|---:|---:|---:|---:|---:|']
    for c in q['cases']:
        med=c.get('travel',c.get('wrist'))['median']
        facts.append(f"| [{c['id']} {c['title']}](Review.html#{c['id']}-0) | {c['frames']} | {pct(c)} | {c['pose']['mean']:.1f} mm | {med:.1f} mm | {c['status'][0]} | {c['flagged']} |")
    facts+=['','## 如何解读','',
      '无输出按未命中计，误差均值只计算有输出的点。两类命中率因关节和阈值不同，分别汇总。全身无输出单位为帧，手部为单手帧。触发提醒的帧按每个动作去重。无输出可能来自出画。','',
      '角色路线和姿势分开检查。原片与还原片各自以完整路线居中并固定相机，使用相同焦距。两侧画面中心可能不同。模板起跳、悬空、落地各自独立，没有额外的游戏角色移动组件。支撑检测只在原片脚掌近地且连续低速时工作，未找到支撑不能证明没有滑步。','',
      '这是受控模板测试，不能代表真人和其他游戏。报警阈值是用于这一批的工程建议值。没有训练或修复动作，没有手工剪除失败帧。详见[方法和复测入口](../README.md)。']
    (base/'Report.md').write_text('\n'.join(facts)+'\n',encoding='utf8')
if __name__=='__main__':page(Path(sys.argv[1]).resolve())

