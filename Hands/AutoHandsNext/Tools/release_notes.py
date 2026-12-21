from handoff import *
from results import allfiles
if __name__=='__main__':
 for key in keys:
  folder=OUT/'Cases'/key
  assert sha(folder/(key+'.ahp'))==sha(OUT/'Player/Windows/NightShift/Content/Takes'/(key+'.ahp'))==sha(R/'Player/Windows/NightShift/Content/Takes'/(key+'.ahp')),key
  if key in BLIND:
   before=OUT/'Checks/FirstPass'/key
   for src in ('render_state.json','sealed.json'):
    p=folder/src;d=before/src
    if p.exists():
     assert p.parent==OUT/'Cases'/key and p.is_file() and not p.is_symlink()
     assert d.is_file() and p.read_bytes()==d.read_bytes()
     p.unlink()
    pp=before/('source-'+src)
    if pp.exists() and pp.read_bytes()==d.read_bytes():pp.unlink()
 gallery(keys,has_bench=True)
 allfiles(keys)
 publish_notes()
 source_notes()
 package()
