"""Build offline report from locked check tables and UE captures."""
from geometry import *
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from types import SimpleNamespace as Row
code=Path(__file__).parent
out=D.parent
def table(name):return load(out/'Checks'/(name+'.json'))
cal=table('calibration');cmp=table('comparison');geo=table('geometry');extras=table('angles')
st=table('stress');times=table('blind')
labels=dict(B0='右前方',B1='左前方',B2='前上方',B3='偏右倾斜',S1='左侧',S2='上方',S3='正前方')
positions=[]
for key,d in {**cal['results'],**extras}.items():
 z=d['knownK']
 positions.append(Row(cls='pick' if key=='B1' else '',name=key+' '+labels[key],axis='%.1f'%d['axisDeg'],fov=d.get('hfov',110),train=z.get('train',d.get('train')),test=z.get('holdout',d.get('test')),mm='%.2f mm'%z['mm'],deg='%.3f°'%z['deg'],px='%.2f px'%z['predictPx']['p90']))
def hits(n):return f'{n:,} · {100*n/2520:.1f}%'
def delta(pair):return f"+{pair['gain']} / −{pair['loss']}"
def state(z):return ' / '.join(map(str,z['states']))
layouts=[]
for k,g in cmp.items():
 a=g['All']['dual']
 assert a['all']['b']==st[k]['nominal']['hits']
 layouts.append(Row(v=k,name=k+' '+labels[k],clear=a['clearB']['n'],occ=a['occ']['b'],single=hits(g['All']['side']['all']['b']),hit=hits(a['all']['b']),wrist='%.2f'%a['b']['median'],index=g['Rifle']['dual']['b']['fingers'][1][1],ten=a['b']['all10'],delta=[delta(a[x])for x in ('all','occ','clear','out')],state=state(a['b'])))
conditions={'A':'主机单路','nominal':'精确同步与机位','knownK':'板标定，镜头已知','fitK':'板标定，同时估算焦距和主点','t-1':'错 −1 帧','t+1':'错 +1 帧','t-2':'错 −2 帧','t+2':'错 +2 帧','t-4':'错 −4 帧','t+4':'错 +4 帧','drift4':'从 0 逐渐错到 +4 帧','drop':'每段副机中断 12 帧','unordered':'相邻帧两两颠倒','dx20':'副机水平位置错 20 mm','yaw1':'副机朝向错 1°','yaw3':'副机朝向错 3°','yaw5':'副机朝向错 5°','yaw10':'副机朝向错 10°','scale105':'板尺寸填大 5%','wrong':'一边步枪，一边手枪','disconnect':'断开整路，直接走 A'}
errors=[]
for key,label in conditions.items():
 z=st['B0'][key]
 errors.append(Row(cls='pick' if key=='nominal' else 'flag' if key in ('t-4','t+4','wrong','yaw3') else '',label=label,hit=hits(z['hits']),occ=z['occ'],med='%.2f'%z['median'],p90='%.2f'%z['p90']))
def spanlabel(x):return f'第 {x[0]}–{x[1]} 帧，共 {x[2]} 帧' if x else '无'
ab=cmp['B1']['All']['dual']
context=dict(positions=positions,layouts=layouts,aw='%.2f'%ab['a']['median'],at=ab['a']['all10'],b1bend='%.2f'%ab['b']['bend'],abend='%.2f'%ab['a']['bend'],failtext=spanlabel(cmp['B1']['Rifle']['fail']['spans']['Rindex']),errors=errors)
def web():
 env=Environment(loader=FileSystemLoader(code),undefined=StrictUndefined,autoescape=True)
 doc='\n'.join(env.get_template(f).render(**context)for f in ('Report.html','Review.html'))
 (out/'Review.html').write_text(doc,encoding='utf8')
 proof=out/'Proof';proof.mkdir(exist_ok=True)
 for name,mode,frame in [('A',0,0),('B1',5,0),('B3',7,0),('lost',7,4)]:
  p=L/'Render'/('Plate'+str(mode))/('%06d.jpg'%frame)
  shutil.copy2(p,proof/(name+'-full.jpg'))
  run(['ffmpeg','-v','error','-y','-i',p,'-vf','crop=1040:650','-q:v',2,proof/(name+'.jpg')])
if __name__=='__main__':web()
