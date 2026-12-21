"""Local release tools. No network, publishing, or distribution."""
from pathlib import Path
import sys,json,shutil,hashlib,zipfile,os
from record import ROOT as R,sha
from screenings import names as labels
from viewer import write,case
DEST=Path(__file__).resolve().parents[1]/'Release.txt'
OUT=Path(DEST.read_text(encoding='utf8').strip()) if DEST.exists() else R/'Release'
DEV=['Tiles','Staple'];BLIND=['Zip','Desk','Braid','Domino'];ALL=BLIND+DEV
SOURCES=dict(Zip='zip_unzip_case/16',Desk='declutter_desk/0',Braid='braid_unbraid/7',Domino='arrange_topple_dominoes/4',Staple='staple_paper/2',Tiles='assemble_disassemble_tiles/4')
def newdir(p):p.mkdir(exist_ok=True,parents=True);return p
def copy(p,q):
 newdir(q.parent)
 if p.resolve()==q.resolve():return
 if q.exists() and q.stat().st_size==p.stat().st_size and sha(p)==sha(q):return
 shutil.copy2(p,q)
 if q.stat().st_size!=p.stat().st_size:raise IOError(p)
def cmd(p,body):
 p.write_bytes(('@echo off\nsetlocal\n'+body+'\nendlocal\n').replace('\n','\r\n').encode('ascii'))
def casefiles(key):
 src=R/'Runs'/key;folder=newdir(OUT/'Cases'/key)
 data=src/'Export'
 for p in data.iterdir():
  if p.is_file():copy(p,folder/p.name)
 for ext in ['.blend','.fbx']:
  if not (folder/(key+ext)).is_file():copy(src/('Auto'+key+ext),folder/(key+ext))
 for tail in ['-UE.mp4','-Compare.mp4','-sync.json']:
  file=key+tail;copy(R/'Review/HD'/file,OUT/('Checks' if tail.endswith('json') else 'Clips')/file)
 for tail in ['-viewport.json','-viewport.csv','-proof.json','-luma.csv']:
  file=key+tail;copy(R/'Check'/file,OUT/'Checks'/file)
 for suffix in ['-between.json','-strain.json']:
  p=src/(('demo' if key in DEV else 'play')+suffix)
  if p.exists():copy(p,OUT/'Checks'/(key+suffix))
 copy(R/'Check'/key/'poses.bin',folder/'poses.bin')
 for p in [src/'sealed.json',src/'render_state.json']:
  if p.exists():copy(p,folder/p.name)
 copy(folder/(key+'.ahp'),R/'Player/Windows/NightShift/Content/Takes'/(key+'.ahp'))
 # Use the standalone launcher here. All take files are stored together beside the game for Tab switching.
 cmd(folder/'Play.cmd',f'start "" "%~dp0..\\..\\Player\\Windows\\NightShift.exe" -Take={key} -LoopReel -Info -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages')
 print('case',key,flush=True)
def game():
 root=R/'Player/Windows'
 for path in root.rglob('*'):
  if not path.is_file():continue
  rel=path.relative_to(root)
  if 'Saved' in rel.parts or path.name.startswith('Manifest_'):continue
  copy(path,OUT/'Player/Windows'/rel)
 cmd(OUT/'01_AutoHands.cmd',r'''if not exist "C:\FlowLab\Hands\AutoHands\AutoHands.cmd" (
 echo The local FlowLab installation was not found.
 pause
 exit /b 1
)
if "%~1"=="" (
 call "C:\FlowLab\Hands\AutoHands\AutoHands.cmd"
) else (
 call "C:\FlowLab\Hands\AutoHands\AutoHands.cmd" "%~f1"
)''')
 cmd(OUT/'02_UE.cmd',r'''start "" "%~dp0Player\Windows\NightShift.exe" -Take=Domino -Info -LoopReel -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages''')
 cmd(OUT/'03_Review.cmd',r'''start "" "%~dp0Review.html"''')
 print('Portable player copied',flush=True)
def gallery(keys,title='Review.html',has_bench=False):
 labels['Cases']='卡片装拆'
 entries=[]
 data=json.loads((R/'Check/Held.json').read_text()) if has_bench else {}
 if has_bench and (R/'Check/ChallengeMetrics.json').exists():data['Cases']=json.loads((R/'Check/ChallengeMetrics.json').read_text())
 for name in keys:
  if name=='Crochet':
   entries.append(case('Crochet','钩针近景',OUT/'Cases/Crochet',OUT/'Clips',OUT,'外部压力测试','Bastique · Wikimedia Commons · CC BY 4.0。手腕多次出画，字幕与遮挡保留。没有设备参考，未计入精度统计。'))
   continue
  summary='EgoDex · test/'+SOURCES.get(name,'sleeve_unsleeve_cards/2')+'。仅供本地非商业研究。'
  if name=='Cases':
   summary='EgoDex · test/sleeve_unsleeve_cards/2。额外测试，第二版规则锁定后处理，仅限本机非商业研究。'
  if name in data:
   rec=data[name]['fusion']
   summary+=f"在能与设备参考对照的 {rec['validTips']:,} 个指尖样本中，未做关节定义转换的腕部相对误差中位数为 {rec['tipLocalMm']['median']:.1f} 毫米，{rec['tip20']:.1f}% 在 20 毫米以内。遮挡和相机合成会影响参考值。"
  entries.append(case(name,labels[name],OUT/'Cases'/name,OUT/'Clips',OUT,'开发片' if name in DEV else ('追加测试' if name=='Cases' else '留出测试'),summary))
 if has_bench:
  ref=R/'Check/per_frame.json'
  if ref.exists():
   scores=json.loads(ref.read_text())
   for k,entry in zip(keys,entries):
    if k in scores:
     rec=scores[k]
     entry['ref']=dict(checks=rec['checks'],frameStats=[row[:2] for row in rec['frameStats']])
 write(OUT/title,entries)
 if title=='Review.html':(R/'Gallery.txt').write_text(str(OUT/title),encoding='utf8')
def package():
 p=newdir(OUT/'Tool')/'AutoHands-Source.zip'
 with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
  def add(f):z.write(f,Path('AutoHands')/f.relative_to(R))
  for f in [R/'AutoHands.cmd',R/'OpenFBX.cmd',R/'RunCLI.cmd',R/'使用说明.md',R/'Build/skincheck.dll',R/'Build/compile.ps1',R/'Build/ship.ps1',R/'NightShift/NightShift.uproject']:
   add(f)
  for d in ('Tools','NightShift/Source','NightShift/Config'):
   for f in (R/d).rglob('*'):
    if not f.is_file() or '__pycache__' in f.parts:continue
    if f.name in ('lens_probe.py','analyze.py','inspect_skin.py','flowcal.py'):continue
    if f.name=='DefaultEngine.ini':
     data='\n'.join(line for line in f.read_text().splitlines() if not line.startswith('SecurityToken='))
     z.writestr((Path('AutoHands')/f.relative_to(R)).as_posix(),data+'\n')
    else:add(f)
  for k in ['SK_Elastic.uasset','SK_Elastic_Skeleton.uasset','M_Skin04.uasset','M_Nail04.uasset','M_Cuff04.uasset','M_Measure.uasset','L_Ego.umap']:add(R/'NightShift/Content/Watch'/k)
  for k in ['Elastic.blend','SK_Elastic.fbx','align.npz','bones.json','elastic.npy','fine.npz','nails.npz','surface.json','template.npz','optimized.npy']:add(R/'Assets'/k)
  for k in ['UnrealEditor-NightShift.dll','UnrealEditor.modules','UnrealEditor.uclasses']:
   f=R/'NightShift/Binaries/Win64'/k
   if f.exists():add(f)
  for f in (R/'Player/Windows/NightShift/Content/Takes').glob('*.ahp'):
   z.write(f,'AutoHands/NightShift/Content/Takes/'+f.name)
  for k in ['LICENSE','NOTICE','WEIGHTS_LICENSE','THIRD_PARTY_NOTICES.md']:
   src=R.parent/'FAH-main'/k
   if src.is_file():z.write(src,'Upstream/FAH/'+k)
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  print('archive',p,len(z.infolist()),p.stat().st_size,flush=True)
if __name__=='__main__':
 fn=sys.argv[1]
 if fn=='cases':
  for n in sys.argv[2:]:casefiles(n)
 elif fn=='game':game()
 elif fn=='source':package()
 elif fn=='gallery':gallery(sys.argv[2:])
 elif fn=='complete':gallery(sys.argv[2:],has_bench=True)
