"""Reproducible verification copies from actual UE game frames. Never uses the reference files."""
from record import *
names={'Tiles':'拼拆磁力片','Staple':'装订纸张','Zip':'取棋与摆棋','Braid':'双手编绳','Desk':'整理桌面','Domino':'排列多米诺骨牌'}
def job(name):
 d=ROOT/'Runs'/name;src='demo' if name in ('Tiles','Staple') else 'play'
 video=ROOT/'Data'/(name+'.mp4')
 folder=ROOT/'Review'/'HD';folder.mkdir(exist_ok=True,parents=True)
 ahp=d/'Export'/(name+'.ahp')
 if not ahp.is_file():raise FileNotFoundError(ahp)
 t=time.time();print('START SCREENING',name,time.ctime(),flush=True)
 imgs=capture(d,ahp,ROOT/'Check',name,src,2560)
 encode(video,imgs,folder,name,names[name],available())
 print('RENDERED',name,'seconds',round(time.time()-t,2),flush=True)
if __name__=='__main__':
 for name in sys.argv[1:]:job(name)