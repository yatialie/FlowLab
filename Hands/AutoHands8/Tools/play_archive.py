from find_play import *
from source_info import get
import re
def main():
 sources={
 'available1':'(title:"Far Cry 5" OR title:"Far Cry 3" OR title:"Far Cry 6" OR title:"Battlefield 1" OR title:"Battlefield 5" OR title:"Battlefield V" OR title:"Battlefield 4" OR title:"Apex Legends") AND licenseurl:*',
 'available2':'(title:"Dying light" OR title:"Dishonored" OR title:"Bioshock" OR title:"Counter-Strike" OR title:"Call of Duty" OR title:"Modern Warfare") AND licenseurl:*',
 'available3':'(title:"Apex Legends" OR title:"Battlefield" OR title:"Call of Duty" OR title:"Warzone" OR title:"Rainbow Six" OR title:"Overwatch" OR title:"FAR CRY" OR title:"Mordhau") AND (subject:"free to use" OR title:"free to use" OR subject:"no commentary" OR title:"no commentary" OR description:"CC-BY" OR description:"free gameplay")',
 'available4':'(title:"The Stanley Parable" OR title:"Fallout 4" OR title:"Skyrim" OR title:"Oblivion" OR title:"Serious Sam" OR title:"Left 4 Dead" OR title:"Cyberpunk 2077" OR title:"Prey" OR title:"Battlefield V" OR title:"World at War" OR title:"Tarkov" OR title:"Black Mesa" OR title:"Halo Infinite" OR title:"Crysis" OR title:"Metro Exodus" OR title:"Dead Island") AND licenseurl:* AND (title:gameplay OR subject:gameplay OR subject:playthrough OR title:longplay OR title:walkthrough)',
 'available5':'(title:"free to use" OR title:"copyright free" OR title:"no copyright") AND (title:"COD" OR subject:"CSGO" OR subject:"first person" OR subject:"first-person" OR title:"fps" OR title:"black ops")'
 }
 with cf.ThreadPoolExecutor(3) as ex:list(ex.map(fetch,sources.items()))
 jobs=[];seen=set()
 for k in sources:
  f=D/(k+'.json')
  if not f.exists():continue
  for a in json.loads(f.read_text(encoding='utf8')):
   key=a['identifier'];name=a['title']; s=' '.join([key,name,str(a.get('subject',''))])
   if key in seen or key.startswith('youtube-') or re.search(r'(?i)podcast|trailer|e3 20|review|news|best of|shorts|announce|teaser|destructoid|rage|hack|cheat|cutscene|montage|credits|music|commercial|edit\.mp4|compilation',s):continue
   if not re.search('(?i)gameplay|walkthrough|playthrough|full.game|multiplayer|longplay|no commentary|deathmatch|1.pov|4k60|play through|60fps|silent play',s):continue
   if not a.get('licenseurl') and not re.search('(?i)free to use|no copyright|copyright free',s):continue
   jobs.append(('pick%03d'%len(jobs),key))
   seen.add(key)
 print(len(jobs),'possible',flush=True)
 with cf.ThreadPoolExecutor(3) as ex:list(ex.map(get,jobs[:54]))
if __name__=='__main__':main()