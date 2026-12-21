from suite import *
def collect():
 name='Crochet';folder=OUT/'Cases'/name
 d,video=maps(name);src=d/'Export'
 check=read_json(src/'runtime.json')
 verify=read_json(src/'Performance-sync.json')
 assert check['capture']['file']==sha(src/'Performance.ahp')
 assert check['capture']['app']==sha(PLAYER) and check['pose']['allFrames'] and check['pose']['frames']==verify['total'] and not verify['blackFrames']
 for file in ['Hands.npz','events.csv','review.csv','tracking.csv','summary.json']:
  copy(src/file,folder/file)
 for ext in ('ahp','blend','fbx'):copy(src/('Performance.'+ext),folder/(name+'.'+ext))
 for k in ['UE','Compare']:copy(src/('Performance-'+k+'.mp4'),OUT/'Clips'/(name+'-'+k+'.mp4'))
 copy(src/'runtime.json',OUT/'Checks/Crochet-proof.json')
 copy(src/'Performance-sync.json',OUT/'Checks/Crochet-sync.json')
 copy(d/'input.json',OUT/'Checks/Crochet-input.json')
 copy(d/'final-between.json',OUT/'Checks/Crochet-between.json')
 if (d/'final-strain.json').exists():copy(d/'final-strain.json',OUT/'Checks/Crochet-strain.json')
 for gamehome in (OUT,R):copy(folder/'Crochet.ahp',gamehome/'Player/Windows/NightShift/Content/Takes/Crochet.ahp')
 cmd(folder/'Play.cmd',r'''start "" "%~dp0..\..\Player\Windows\NightShift.exe" -Take=Crochet -LoopReel -Info -windowed -ResX=1600 -ResY=900 -NoSplash -NoScreenMessages''')
 print('Collected external',check['pose']['frames'],flush=True)
def read_json(f):return json.loads(f.read_text())
if __name__=='__main__':collect()