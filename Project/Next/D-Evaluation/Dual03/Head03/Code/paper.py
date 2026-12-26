"""Vector A4 wall plates and physical-size verification. Marker bits from local OpenCV."""
from pathlib import Path
import sys,json
root=Path(__file__).resolve().parents[6]
dest=root/'Deliveries/NightShift-Head03'
qa=root/'Hands/LensLab_Head03/QA'
if sys.argv[1]=='bits':
 import cv2
 dic=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
 (qa/'bits.json').write_text(json.dumps([cv2.aruco.generateImageMarker(dic,j,6).tolist()for j in range(31,35)]))
elif sys.argv[1]=='pdf':
 from reportlab.pdfgen.canvas import Canvas
 from reportlab.lib.pagesizes import A4
 from reportlab.lib.units import mm
 from reportlab.pdfbase import pdfmetrics
 from reportlab.pdfbase.ttfonts import TTFont
 pdfmetrics.registerFont(TTFont('ZH','C:/Windows/Fonts/msyh.ttc',subfontIndex=0))
 pdf=Canvas(str(dest/'Wall-A4.pdf'),pagesize=A4)
 pdf.setTitle('FlowLab  Head03  /  A4  ·  110 mm')
 bits=json.loads((qa/'bits.json').read_text())
 for side in range(2):
  def label(x,y,t,size=9,rot=0):
   pdf.saveState();pdf.translate(x*mm,y*mm);pdf.rotate(rot);pdf.setFont('ZH',size);pdf.setFillColorRGB(.14,.22,.27);pdf.drawCentredString(0,-size*.38,t);pdf.restoreState()
  label(105,287,'↑  上方     /     '+('左页   L'if side==0 else '右页   R')+'     /     FLOWLAB   HEAD 03',11)
  label(105,9,'A4  原尺寸 100%     ·     黑框边长 110 mm     ·     两页中心间距 700 mm')
  label(105,148.5,'左页     31   /   32'if side==0 else '右页     33   /   34',10)
  for j in range(2):
   idx=side*2+j
   cy=148.5+(70 if j==0 else -70)
   for r,line in enumerate(bits[idx]):
    for i,px in enumerate(line):
     if px==0:
      pdf.setFillColorRGB(0,0,0);pdf.rect((50+i*110/6)*mm,(cy+55-(1+r)*110/6)*mm,110/6*mm,110/6*mm,fill=1,stroke=0)
   label(29,cy,'ID   '+str(idx+31),10,90)
   label(181,cy,'110 mm',9,90)
  pdf.setLineWidth(.4);pdf.setStrokeColorRGB(.15,.23,.28)
  for x in [14,196]:pdf.line((x-5)*mm,148.5*mm,(x+5)*mm,148.5*mm)
  pdf.showPage()
 pdf.save()
else:
 import cv2,numpy as np
 det=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(0))
 for j in (1,2):
  g=cv2.imread(str(qa/f'paper-{j}.png'),0)
  c,ids,_=det.detectMarkers(g)
  assert sorted(ids.ravel().tolist())==[29+2*j,30+2*j]
  wh=np.mean([np.ptp(x[0],axis=0)for x in c],axis=0)/np.array(g.shape[::-1])*[210,297]
  sep=abs(c[0][0,:,1].mean()-c[1][0,:,1].mean())/len(g)*297
  print('A4',ids.ravel(),wh,sep)
  assert max(abs(wh-110))<.35 and abs(sep-140)<.35

