"""Per-view full raster four-panel comparison and encoded frame audit.
Reuse the sealed header styling; the old capture path and crop logic are never invoked.
"""
from geometry import *
import importlib.util
spec=importlib.util.spec_from_file_location('style',L.parent/'LensLab_Dual01/Scripts/film.py')
style=importlib.util.module_from_spec(spec)
spec.loader.exec_module(style)
batch=load(D.parent/'Checks/batch.json')
def frames(k,detail,speed,sample=None):
 assert not detail and sample is None
 n=load(I/(k+'.json'))['frames']
 data={name:dict(np.load(E/(k+'-'+name+'.npz')))for name in ('Single','Dual')}
 inputs={}
 for cam in 'AB':
  p=D/'Original'/(k+'-'+cam+'.mp4')
  assert sha(p)==load(I/(k+'.json'))[cam]
  inputs[cam]=style.video(p)
 offsets={}
 for mode in ('Single','Dual'):
  meta=next(z for z in batch['map'] if z['mode']==mode and z['v']==keyV and z['k']==k)
  proof=load(E/(k+'-'+mode+'-ue.json'))
  assert proof['checkpoint']==meta['lock']==sha(E/'lock.json')
  assert proof['ue']['offset']==meta['start'] and proof['ue']['cfg']['track']==meta['track'] and meta['count']==n
  offsets[mode]=meta['start']
 sheet=np.full((2160,3840,3),[28,18,8],'u1')
 bar=style.Image.new('RGB',(style.W,90),style.SLATE)
 g=style.ImageDraw.Draw(bar)
 g.rounded_rectangle((26,21,34,68),3,fill=style.GOLD)
 for x,label,col,size in [(60,'副机 '+keyV+'   '+['右前方','左前方','前上方'][V],style.GOLD,41),(615,'原始取景   /   水平视野 110°',style.SOFT,32),(1170,'同帧指尖误差 < 20 mm',style.INK,34)]:
  g.text((x,43),label,fill=col,font=style.font(size),anchor='lm')
 bar=cv2.cvtColor(np.asarray(bar),cv2.COLOR_RGB2BGR)
 for i in range(n):
  for slot,mode in enumerate(('A','B','Single','Dual')):
   row,col=divmod(slot,2)
   if mode in inputs:
    ok,im=inputs[mode].read()
    assert ok and im.shape==(2160,3840,3)and round(inputs[mode].get(1))==i+1
   else:
    im=cv2.imread(str(L/'Render/B0/Full'/('%06d.jpg'%(i+offsets[mode]))))
    assert im.shape==(1080,1920,3)
   sheet[style.subframe(row,col)]=cv2.resize(im,(style.W,style.H),interpolation=cv2.INTER_AREA)
   x=80+1920*col;y=1080*row
   sheet[y:y+90,x:x+style.W]=bar if mode=='B' else style.header(k,mode,i,n,speed,False,data)
  sheet[0:5,80:1840]=[60,45,28]
  sheet[0:5,80:80+round(style.W*(i+1)/n)]=[203,229,112]
  yield i,sheet
 for cap in inputs.values():
  assert not cap.read()[0];cap.release()
if __name__=='__main__':
 style.board_frames=frames
 style.build('Compare')
 path=E/'Compare-verified.json'
 meta=load(path);meta.update(layout='A full, '+keyV+' full, UE Single, UE Dual; full rasters rescaled to 1760x990',batch=sha(D.parent/'Checks/batch.json'),script=sha(Path(__file__)))
 save(path,meta)

