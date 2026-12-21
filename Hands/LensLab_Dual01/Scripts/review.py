"""Create a local review player using only the two measured movies and the readback tables."""
from dual import *
def main():
 data={}
 def mm(x):return float(x) if np.isfinite(x) else None
 for k in M:
  cols=[]
  for name in ('Mono','Single','Dual'):
   d=dict(np.load(E/(k+'-'+name+'.npz')))
   cols.append([dict(h=int(d['hit'][i].sum()),r=int(d['hit'][i,1].sum()),w=list(map(mm,d['wrist'][i])),t=list(map(mm,d['tip'][i,1])),s=[('双路'if d['A'][i,h]and d['B'][i,h]else '主机' if d['A'][i,h]else '副机' if d['B'][i,h]else '推算' if d['valid'][i,h]else '缺失')for h in range(2)])for i in range(len(d['valid']))])
  data[k]=list(zip(*cols))
 out=(S/'review.html').read_text('utf8').replace('/*ROWS*/null',json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False))
 (D/'Review.html').write_text(out,encoding='utf8')
 for k in M:
  for mode in ('Mono','Single','Dual','Source'):
   cmd=command(T/(k+'-'+mode+'.src'),0,1920,mode=='Source')+['-LoopReel']
   line='@echo off\r\nstart "" '+sp.list2cmdline([str(x)for x in cmd])+'\r\n'
   target=D/'Cases'/(k+'-'+mode);target.mkdir(exist_ok=True)
   (target/'Play.cmd').write_bytes(line.encode('ascii'))
   if mode=='Dual':(D/('UE-'+k+'.cmd')).write_bytes(line.encode('ascii'))
  cmd=command(T/(k+'-Source.src'),4,1920,True)+['-LoopReel']
  (D/'Cases'/(k+'-Source')/'RightFront.cmd').write_bytes(('@echo off\r\nstart "" '+sp.list2cmdline([str(x)for x in cmd])+'\r\n').encode('ascii'))
if __name__=='__main__':main()
