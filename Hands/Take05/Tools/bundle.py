"""Assemble a self-contained editable project using the matching UE 5.9 locally installed on this computer."""
from pathlib import Path
import shutil,zipfile,json,sys,os
L=Path(__file__).resolve().parents[1];src=L/'NightShift'
out=Path(sys.argv[1]);name=sys.argv[2]
dest=out/'NightShift';dest.mkdir(parents=True,exist_ok=True)
rel=['NightShift.uproject','Config/DefaultEngine.ini','Config/DefaultInput.ini','Content/Timing/Letter.csv','Binaries/Win64/UnrealEditor-NightShift.dll','Binaries/Win64/UnrealEditor.modules']
rel+=[str(p.relative_to(src)) for p in (src/'Source').rglob('*') if p.is_file() and p.suffix.lower() in ['.cpp','.h','.cs']]
for p in (src/'Content'/'Watch').glob('*'):
 if not p.is_file():continue
 if p.stem.startswith(('AN_','SK_')) and not p.stem in ['AN_'+name,'SK_'+name,'SK_'+name+'_Skeleton']:continue
 if p.stem in ['M_Pattern','T_Pattern','M_Script','T_Script']:continue
 if p.suffix in ('.uasset','.umap','.uexp','.ubulk'):rel.append(str(p.relative_to(src)))
for n in rel:
 f=dest/n;f.parent.mkdir(parents=True,exist_ok=True)
 if n=='Config/DefaultEngine.ini':
  c=(src/n).read_text(encoding='utf-8-sig')
  f.write_text(c.split('[/Script/AndroidFileServerEditor')[0]+'[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]\nbEnablePlugin=False\nbAllowNetworkConnection=False\n',encoding='utf8')
 else:shutil.copy2(src/n,f)
assert (dest/'Content'/'Watch'/('AN_'+name+'.uasset')).is_file()
for index,tag,flags in [(1,'Play','-Showcase -LoopReel'),(2,'Inspect',''),(3,'Low','-Showcase -LoopReel -Side'),(4,'Top','-Showcase -LoopReel -Overhead')]:
 cmd=dest/('%02d_%s.cmd'%(index,tag));rel.append(cmd.name)
 script='''@echo off
setlocal
set "Editor=C:\\Program Files\\Epic Games\\UE_5.9\\Engine\\Binaries\\Win64\\UnrealEditor.exe"
if not exist "%Editor%" (echo Unreal Engine 5.9 is required. & pause & exit /b 1)
start "" "%Editor%" "%~dp0NightShift.uproject" /Game/Watch/L_Letter -game '''+flags+''' -windowed -ResX=1920 -ResY=1080 -NoSplash -NoScreenMessages -NoTextureStreaming -ModelContextProtocolPort='''+str(8750+index)+'''
endlocal
'''
 cmd.write_text(script,encoding='ascii')
readme=dest/'使用说明.md'
readme.write_text('''# 北岭档案室 · 取信
这是 UE 5.9 独立测试工程，地图为 /Game/Watch/L_Letter。需要本机已安装的 Unreal Engine 5.9。播放脚本直接进入游戏模式，不需要打开编辑器界面。若引擎装在其他目录，调整脚本里的 Editor 路径。已包含 C++ 源码与本机编译的 Windows 编辑器模块。

- 01_Play.cmd 按玩家视角连续循环。自动重播时会从收尾切回首帧。
- 02_Inspect.cmd 进入手动模式。按 E 或单击左键逐段前进，回车连续播放。
- 03_Low.cmd 从桌面高度观察纸边与指腹。
- 04_Top.cmd 从上方看手指和纸张的同步。

按空格暂停或继续，暂停时左右方向键逐帧移动。V 切换四个机位，F 切换四分之一速，慢放时停用声音。数字 1 至 5 跳转，R 重置，Home 复位观察偏移。按住鼠标右键环视，WASD、Page Up 和 Page Down 移动观察机位，按住左 Shift 水平移动鼠标拖动时间，Alt + F4 退出。镜头大幅偏离设计位置时可能看到手臂截面或场景边界。

本段从桌面拿起信封，左手接稳信封，右手抽出卡片。完整表演 6 秒。手、信封、卡片及自由边的变形已烘焙，适用于当前道具位置。声音为后制拟音。项目仅作本地研究与审片，未接入其他项目。
''',encoding='utf8')
rel.append(readme.name)
zipname=out/'Letter-UE59.zip'
with zipfile.ZipFile(zipname,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for n in sorted(rel):z.write(dest/n,'NightShift/'+str(Path(n).as_posix()))
with zipfile.ZipFile(zipname) as z:
 assert z.testzip() is None and len(z.namelist())==len(rel)
 print('OK',zipname,len(rel),zipname.stat().st_size)
