"""Full-frame review sheet. Only accesses finished RGB clips and public grip timing."""
from pathlib import Path
import csv,cv2,sys
from PIL import Image, ImageDraw, ImageFont
base=Path(__file__).resolve().parents[5]/'Results/Object01'
lab=base/'UE'
series='S4' if '--s4' in sys.argv else 'S3'
out=lab/(series+'Proof')
out.mkdir(exist_ok=True)
events={r['event']:int(r['frame']) for r in csv.DictReader((base/'Grip'/series/'motion_events.csv').open(encoding='utf8'))}
frames=[0,events['grip'],events['apex'],events['land'],events['withdraw']+10]
labels=['接近前','握紧候选','最高点','着桌候选','撤手']
if series=='S4':
    frames=[0,36,96,134,153]
    labels=['接近前','道具接管','最高点','落桌解除','撤手']
files=[lab/'S3Source/Input/A.mp4',lab/(series+'-Normal')/'UE.mp4',lab/(series+'-Both')/'UE.mp4']
font=lambda size:ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',size)
main=Image.new('RGB',(1544,861),'#151e22')
draw=ImageDraw.Draw(main)
for i,k in enumerate(labels):
    draw.text((99+i*308,9),f'{k}   F{frames[i]}',font=font(18),fill='#fbfffe')
for r,(file,title) in enumerate(zip(files,('原片 A  ·  原有 UE 程序动作','目标 UE  ·  标准杯，原位','目标 UE  ·  杯径 80%，前移 3.5 cm、右移 5 cm'))):
    top=44+r*272
    draw.text((8,top),title,font=font(17),fill='#94e4cf')
    cap=cv2.VideoCapture(str(file));assert cap.get(cv2.CAP_PROP_FPS)==30
    for t in range(max(frames)+1):
        ok,bgr=cap.read();assert ok
        if t in frames:
            assert bgr.shape==(1440,1920,3)
            im=Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)).resize((304,228),Image.Resampling.LANCZOS)
            main.paste(im,(4+frames.index(t)*308,top+28))
    cap.release()
target=out/(series+'-Contact.jpg')
main.save(target,quality=95,subsampling=0)
print(target)

