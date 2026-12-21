from suite import *
d,video=maps('Crochet')
audit('Crochet','final',d,OUT/'Clips/Crochet-UE.mp4',OUT/'Checks')
for name in ['Tiles','Staple','Zip','Desk','Braid','Domino','Cases']:
 d,video=maps(name)
 copy(d/'final-strain.json',OUT/'Checks'/(name+'-strain.json'))
first=Path((R/'Check/crochet_trial1.txt').read_text())
second=Path((R/'Check/crochet_run.txt').read_text())
import numpy as np
agree={}
for k in ['ahead','return','fusion']:
 a=dict(np.load(first/(k+'.npz')));b=dict(np.load(second/(k+'.npz')))
 agree[k]={key:bool(np.array_equal(a[key],b[key],equal_nan=True))for key in ('xyz','uv','track','score','fingers','source') if key in a}
agree['samePlaybackFile']=sha(first/'Export/Performance.ahp')==sha(second/'Export/Performance.ahp')
(OUT/'Checks/Retry.json').write_text(json.dumps(agree,indent=2))
print(agree)