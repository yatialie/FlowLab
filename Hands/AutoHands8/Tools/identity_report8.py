"""Describe the extra display check without folding it into the blind measurement."""
import json
def read(p):return json.loads(p.read_text(encoding='utf8'))
def explain(docs,q):
 current=read(q/'Campaign-count.json')['v8'];before=read(q/'Initial/Campaign-count.json');base=before['v7'];trial=before['v8']
 scores=read(q/'identity_result.json');impact=read(q.parent/'Cases/Campaign/visibility_decisions.json')
 paragraph=['### 首次盲测与新增的重复轨迹检查','',
 '先锁定识别与重定向流程，再用新录像完成首次盲测。本片里有时会把武器两侧露出的同一只手误认为两只。观察到这个问题后，另做了一层通用显示检查。交付版已经看过本片的首次结果，不能当成第二次独立盲测。','',
 '| 七分钟原画面 | 手数相符 | 少算 | 多算 | 原画有手时相符 | 两手都出现时相符 |','|---|---:|---:|---:|---:|---:|']
 for name,r in [('旧流程',base),('锁定版',trial),('加去重检查后的交付版',current)]:
  paragraph+=[f"| {name} | {r['matches']}/{r['eligible']} | {r['under']} | {r['over']} | {r['matchIfVisible']}/{r['atLeastOneVisible']} | {r['matchTwo']}/{r['expectedTwo']} |"]
 paragraph+=['',f"新增规则仅检查补出来的轨迹。如果大部分可见关节长期落入另一只已跟踪的手，且没有足够独立的手指证据，撤回这段新增显示。共撤回 {impact['rejected']:,} 个单手帧，未改动任何保留下来的三维位置和旋转，未删除视频帧。两个 VR 回归片和原合成遮挡基准的输出未变。前后对照见[首次手数](Checks/Initial/Campaign-count.csv)、[首次 UE 动作](Checks/Initial/Play.cmd)、[去重记录](Cases/Campaign/visibility_decisions.json)。",'',
 '### 另一个时间区间的验证','',
 '在新规则锁定后，另取相同战役的 11 分 50 秒至 13 分 50 秒，与七分钟正片没有重叠。测试以 20 fps 运行，原片每隔 2.5 秒抽一次，第一点为第 1.25 秒。该测试有 48 个原始抽查点。与同一游戏的其他片段相比，换游戏和角色仍可能有更大差异。','',
 '| 两分钟片段 | 可判断的手数相符 | 原片有手时相符 | 少算 | 多算 |','|---|---:|---:|---:|---:|']
 for n,k in [('旧流程','old'),('锁定版','v8'),('加去重检查','guard')]:
  z=scores[k]
  paragraph.append(f"| {n} | {z['correctCount']}/{z['n']} | {z['visibleMatch']}/{z['visible']} | {z['low']} | {z['high']} |")
 paragraph+=['',f"其中 {scores['rejectedHandFrames']} 个单手帧被新规则隐藏。无法判定的抽查点没有计分。参见[规则摘要](Checks/identity_lock.json)、[原片记录](Checks/independent_annotations.json)、[逐点结果](Checks/identity_count.csv)。",'']
 at=docs.index('### 画面位置抽查');docs[at:at]=paragraph
 at=docs.index('## 原 34.2% 的复测')
 alt=read(q/'obstacle_after.json')
 docs[at:at]=[f"前述重遮挡表中的新版为首次锁定版。新增重复轨迹检查后，有手的 {alt['n']} 个重遮挡时刻里，交付版手数相符 {alt['matches']} 个，少算 {alt['under']} 个，多算 {alt['over']} 个。见[去重后的重遮挡统计](Checks/obstacle_after.json)。",'']
 return docs