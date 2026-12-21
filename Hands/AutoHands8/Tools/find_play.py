from pathlib import Path
import requests,json,time,concurrent.futures as cf
D=Path(__file__).resolve().parents[1]/'Sources'
def fetch(item):
 k,term=item
 q=f'mediatype:movies AND ({term}) AND NOT (title:VR OR subject:VR OR title:360video)';params={'q':q,'fl[]':['identifier','title','description','creator','licenseurl','downloads','subject'],'sort[]':'downloads desc','rows':180,'output':'json'}
 try:
  f=D/(k+'.json')
  if f.exists():a=json.loads(f.read_text(encoding='utf8'))
  else:
   r=requests.get('https://archive.org/advancedsearch.php',params=params,timeout=35)
   a=r.json()['response']['docs']
   f.write_text(json.dumps(a,ensure_ascii=False),encoding='utf8')
  print('ITEMS',k,len(a),sum('licenseurl'in s for s in a),flush=True)
 except Exception as e:print(k,str(e)[:125],flush=True)
data=dict(dying='title:"dying light" AND (subject:gameplay OR title:gameplay OR subject:walkthrough OR title:walkthrough OR title:playthrough)',far='title:"far cry" AND (subject:gameplay OR title:gameplay OR subject:walkthrough OR title:walkthrough OR title:playthrough)',mirror='title:"mirrors edge" OR title:"mirror\'s edge"',battle='(title:"battlefield 1" OR title:"battlefield 4" OR title:"battlefield 3") AND (subject:gameplay OR title:gameplay OR title:playthrough OR subject:walkthrough OR title:multiplayer)',reb='(title:"resident evil 7" OR title:"outlast" OR title:"resident evil village") AND (subject:gameplay OR title:gameplay OR title:playthrough OR title:walkthrough)',fps='(title:"insurgency" OR title:"tarkov" OR title:"csgo" OR title:"cs:go") AND (subject:gameplay OR title:gameplay OR title:playthrough OR title:walkthrough)',rust='(title:"rust" OR title:"counter-strike 2" OR title:"prey 2017" OR title:"the forest") AND (title:gameplay OR subject:gameplay OR title:walkthrough OR title:playthrough)',bioshock='(title:"bioshock" OR title:"dishonored" OR title:"atomic heart") AND (subject:gameplay OR title:gameplay OR title:walkthrough OR title:playthrough)')
if __name__=='__main__':
 with cf.ThreadPoolExecutor(3) as ex:list(ex.map(fetch,data.items()))