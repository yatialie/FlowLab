"""Create independent copies of the general observation and hand-fit modules. Do not modify the baseline."""
from dual import *
for name in ['recover.py','bind.py','ray_eval.py','joints_eval.py','evidence.py']:
 s=(PREV/'Scripts'/name).read_text('utf8')
 if name=='evidence.py':
  s=s.replace(" fx=cal['K']", " cal['K']=cal['optics'][cam]\n fx=cal['K']")
  # The video-only depth prior uses unscaled network predictions. No lengths from the UE mannequin.
  a=s.index(' # Scale the absolute monocular prior')
  b=s.index(' rays=unit(',a)
  s=s[:a]+" scale=1.0\n"+s[b:]
 (L/'Scripts'/name).write_text(s,encoding='utf8')

