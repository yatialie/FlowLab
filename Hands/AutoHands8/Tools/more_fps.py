from source_info import *
def more():
 ds={}
 for cat in ('battle','far','fps','dying','bioshock','reb','rust'):
  items=json.loads((D/(cat+'.json')).read_text(encoding='utf8'))
  for row in items:
   key=row['identifier']
   if any(x in key.lower()for x in ['free','1080p','no-commentary','fps-gameplay','insurgency-sandstorm','counter-strike-2-gameplay','-gameplay-pc','far-cry-5-gameplay','colorful','battlefield-1-multiplayer','escape-from-tarkov','-longplay-pc','full-playthrough','play-through','full-game-walkthrough','diying','speedrun-']) and not key.startswith('youtube'):ds[cat+'-'+str(len(ds))]=key
 with cf.ThreadPoolExecutor(4) as tx:list(tx.map(get,list(ds.items())[:37]))
if __name__=='__main__':more()