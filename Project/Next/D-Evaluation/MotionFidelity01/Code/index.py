"""Build a portable joint index. Native Game01 remains locked and is addressed relatively."""
from library import *
import csv
report=ROOT/'Report';g=ROOT.with_name('Game01')
def make():
    old=read(ROOT/'Library/variants.json')
    sources={r['id']:r for r in read(ROOT/'Library/library.json')['cases']}
    timing={r['id']:r for r in read(ROOT/'Audit/Intake3/pts.json')}
    branches=list(csv.DictReader((ROOT/'Audit/Intake3/branches.csv').open(encoding='utf-8-sig')))
    pairs=read(report/'paired.json')
    prior=read(g/'Report/results.json')
    tables={r['id']:r for r in pairs['cases']}
    jobs={r['id']:r for r in read(report/'field.json')}
    assets={r['id']:r for r in read(g/'Library/library.json')['cases']}
    movies=read(ROOT/'Audit/movies.json')
    items=[]
    for c in prior['cases']:
        k=c['id'];cam=assets[k];isbody=c['mode']=='body'
        name=c['title'];cue=min(c['frames']-1,{'B07':4,'B03':40,'B11':10,'B16':16,'H03':19}.get(k,c['frames']//2))
        base='../../Game01/';n=c['frames']
        stamp=[round(i/30,7) for i in range(n)]
        modes=[['三路对比' if isbody else '原版对照','Clips/'+k+'.mp4' if isbody else base+'Report/Clips/'+k+'.mp4',stamp],['原动作',base+'Library/'+k+'/rgb.mp4',stamp]]
        if isbody:
            x=tables[k]['old'];y=tables[k]['new']
            stats=[['旧版达标',f"{x['score']['percent']:.1f}%"],['FlowLab 达标',f"{y['score']['percent']:.1f}%"],['路线中位误差',f"{x['travel']['median']:.0f} → {y['travel']['median']:.0f} mm"],['缺失帧',f"{x['status'][0]} → {y['status'][0]}"]]
            note={'B07':'快速冲刺开头，FlowLab 的第 0–5 帧没有输出，旧版第 6 帧无效。两条路线均明显失真。','B11':'看出手前后的右肘和移动方向，尤其是第 10 帧。','B03':'后退的关节姿态更接近参考，移动距离仍有误差。','B04':'姿态命中提高，横移路线误差增加。','B14':'检查蓄力与出手。路线中位误差高于旧版。','B16':'这次受击动作仍有明显偏差。重点观察左手和落脚。'}.get(k,'每帧 15 点相对骨盆位置，误差严格小于 100 mm 计达标。缺失计失败，路线独立评分。')
        else:
            stats=[['指尖达标',f"{c['score']['percent']:.1f}%"],['腕部中位误差',f"{c['wrist']['median']:.1f} mm"],['原片帧数',str(n)]]
            note='沿用 Game01 R01 的 UE 第一人称手部结果，按同侧手腕相对指尖位置、20 mm 以内评分。没有旧版同任务结果。'
        links=[['原评测页',base+'Report/Review.html#'+k+'-'+str(cue)],['原始素材',modes[1][1]],['关节记录',('game-frames.csv' if isbody else base+'Report/frames.csv')]]
        items.append(dict(key=k,id=k,title=name,kind='body' if isbody else 'hands',group=c['group'],status='新旧对比' if isbody else '封存复算',thumb=base+'Library/'+k+f'/{cue:06}.jpg',stats=stats,note=note,modes=modes,links=links,mark=cue/30,digest=cam['proof']['rgb'],source='本机 UE 5.9 · Game01  /  30 fps',risk=k in ['B07','B04','B14','B16']))
    fieldnotes={'M002':'壶铃未重建。检查蹲深、肘膝关系和双手间距。','M007':'原始 60 fps 转为 30 fps。侧踢的 100 个源帧对应 50 个工作帧。','M034':'纵跳末尾第 113–116 帧无输出。另有 3 帧突跳提醒。','M037':'后手翻起始 15 帧无输出，中途 12 帧主体框来自推算。重点看翻转与落地。','M040':'画面只见小腿和脚，但流程生成了整个人。上半身没有画面依据，不能据此确认跑姿。','M043':'变帧率输入从 0.25 秒开始，154 个源帧转为 240 个工作帧。工作帧数不能代表独立观测数。','M055':'拦截失败。没有人物轨迹，默认流程退回整幅图像，仍生成 60 帧人体。本片只用于复现失败。'}
    for v in old:
        k=v['id'];key=v['key'];c=sources[k];t=timing[k];real=jobs.get(k);neg=bool(v.get('expectation'))
        name=v['title'];source='';links=[];modes=[];stats=[]
        rel='../Reference/P9/';meta='../Library/'+k+'/'
        if real:
            modes.append(['FlowLab 实测','Field/'+k+'.mp4',[round(i/30,7) for i in range(real['canonical'])]])
            stats=[['原片 → 工作帧',str(t['frames'])+' → '+str(real['canonical'])],['主体框检出',str(real['direct'])],['推算',str(real['estimated'])],['无效生成' if real['invalid'] else '缺失',str(real['invalid'] or real['missing'])]]
            links.extend([['逐帧时间表','field-frames.csv'],['识别记录','../Runs/R01/'+k+'/recognition.json']])
        if not neg:
            row=next(b for b in branches if b['历史分支']==key)
            source=row['署名']+'  /  '+row['许可']
            path=rel+key+'/'
            for branch in [key]+([v['pair']] if v.get('pair') else []):
                modes.append(['旧版视觉' if branch!=key else '旧版骨架',rel+branch+'/comparison.mp4',movies[branch+'/comparison.mp4']])
            thumb=path+'frame.jpg'
            links.extend([['历史审片数据',path+'review.json'],['旧版 FBX',path+'grounded.fbx']])
            modes.append(['原片回放',path+'source.mp4',movies[key+'/source.mp4']])
        else:
            source='历史拦截测试  /  '+key
            thumb=('../Reference/P9/mflegs/frame.jpg' if k=='M040' else 'blank.jpg')
            modes.append(['原片回放',meta+'rgb.mp4',[round(x-t['pts'][0],7) for x in t['pts']]])
            links.append(['旧版拦截记录','../Reference/History/External/cases/'+key+'.json'])
        links.insert(0,['保存的原片',meta+c['original']])
        if not stats:stats=[['原片帧数',str(t['frames'])],['分辨率',f"{t['width']} × {t['height']}"],['旧版分支','2' if v['pair'] else '1']]
        note=fieldnotes.get(k,v['note'] or '保留原片、历史骨架和任务元数据，尚未重新运行 FlowLab。')
        if key=='legsVis':note='旧版会拦截「只取全身可见段」。FlowLab 没有同名选项，此处复用 M040 默认模式测试。'+note
        if k=='M032':note+=' 旧 Ogg 原件有数据包警告，115 个画面帧的数量与时序一致。'
        cue=t['pts'][v['cue']]-t['pts'][0]
        if k in ['M034','M037','M040','M055']:cue={'M034':114,'M037':7,'M040':27,'M055':28}[k]/30
        items.append(dict(key=key,id=k,title=name,kind='negative' if neg else 'legacy',group=v['group'],status='误生成' if k=='M055' else ('范围不符' if k=='M040' else ('已实测' if real else '已迁入')),thumb=thumb,stats=stats,note=note,modes=modes,links=links,mark=round(cue,6),digest=c['proof']['source'],source=source,risk=k in ('M034','M037','M040','M055'),fresh=bool(real)))
    assert len(items)==81 and len(set(r['key'] for r in items))==81 and len({r['digest'] for r in items})==75
    for r in items:
        for path in [r['thumb']]+[m[1] for m in r['modes']+r['links']]:
            p=(report/path.split('#')[0]).resolve()
            assert p.is_relative_to(ROOT.parent) and p.is_file(),p
    q=dict(format='FlowLab.test.union.1',pathBase='../Report',game01Hash=sha(g/'Library/library.json'),regressionHash=sha(ROOT/'Library/library.json'),entries=len(items),uniqueInputs=len(set(x['digest'] for x in items)),cases=items)
    save(ROOT/'Library/merged.json',q)
    with (report/'catalog.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['编号','键','动作','分类','状态','输入指纹','默认画面','说明'])
        for r in items:w.writerow([r['id'],r['key'],r['title'],r['group'],r['status'],r['digest'],r['modes'][0][1],r['note']])
    template=(ROOT/'Code/review.html').read_text(encoding='utf8')
    (report/'Review.html').write_text(template.replace('/* DATA */',json.dumps(items,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')),encoding='utf8')
    print(len(items),q['uniqueInputs'])
if __name__=='__main__':make()
