"""Assemble local, versioned launchers. Leave the old software and any custom start file intact."""
from pathlib import Path
from stages import R
from shutil import copy2
from record import sha
import sys,os
O=Path((R/'Release.txt').read_text(encoding='utf8').strip())
def write(file,data):
 file.write_bytes((data.replace('\r','').strip()+'\n').replace('\n','\r\n').encode('ascii'))
def wrappers(final=False):
 copy2(R/'使用说明.md',O/'使用说明.md')
 write(O/'01_AutoHands.cmd','@echo off\ncall "'+str(R/'AutoHands.cmd')+'" %*')
 default=' -Take=00_Campaign' if final else ''
 write(O/'02_UE.cmd','@echo off\nstart "" "%~dp0Windows\\NightShift.exe"'+default+' -Info -LoopReel -windowed -ResX=1920 -ResY=1080 -NoSplash -NoScreenMessages')
 write(O/'03_Review.cmd','@echo off\nstart "" "%~dp0Review.html"')
 write(O/'04_OpenFBX.cmd','@echo off\ncall "'+str(R/'OpenFBX.cmd')+'" %*')
 if final:
  assert (O/'Cases/Campaign/Campaign.ahp').is_file()
  assert (O/'Windows/NightShift/Content/Takes/00_Campaign.ahp').is_file()
  assert (O/'Review.html').exists()
  dest=R.parents[1]/'05_AutoHands.cmd';old=R.parents[1]/'05_AutoHands_v7.cmd'
  template='@echo off\ncall "%~dp0Hands\\AutoHandsNext\\AutoHands.cmd" %*'
  updated=template.replace('AutoHandsNext','AutoHands8')
  prev=dest.read_text(encoding='ascii').strip()
  if prev==updated:assert old.exists();return
  if prev!=template:raise ValueError('Custom launcher detected, keep it unchanged')
  if not old.exists():copy2(dest,old)
  assert old.read_text(encoding='ascii').strip()==prev
  temp=dest.with_suffix('.auto8-stage')
  write(temp,updated)
  assert (R/'AutoHands.cmd').is_file() and (R/'Player/Windows/NightShift.exe').is_file()
  temp.replace(dest)
  print('Installed',dest,old,flush=True)
if __name__=='__main__':wrappers('commit' in sys.argv)