from find_play import *
def get(x):
 name,key=x
 try:
  file=D/(name+'.metadata')
  if not file.exists():
   val=requests.get('https://archive.org/metadata/'+key,timeout=35);val.raise_for_status()
   meta=val.json()
   if not meta.get('files'):raise ValueError('no files')
   file.write_text(json.dumps(meta,ensure_ascii=False),encoding='utf8')
  data=json.loads(file.read_text(encoding='utf8'))
  picks=[f for f in data['files'] if f['name'].lower().endswith(('.mkv','.mp4','.webm','.avi','.mov')) and int(f.get('size','0'))>1000000]
  print(name,key,[(f['name'][-36:],f.get('width'),f.get('height'),f.get('length'),int(f.get('size','0'))//1000000)for f in picks[:7]],flush=True)
 except Exception as e:print('FAIL',name,str(e)[:142],flush=True)
ids={}
for key in ['battle','far','mirror','reb']:
 for row in json.loads((D/(key+'.json')).read_text(encoding='utf8')):
  it=row['identifier']
  for name,prefix in [('bf4','battlefield-4-play-station-4-pal'),('far3','far-cry-3-xbox-360'),('far4','far-cry-4-xbox-360'),('far2','far-cry-2-xbox-360'),('parkour','mirrors-edge-xbox-360'),('outlast','TOT-Program1-DC')]:
   if it.startswith(prefix):ids[name]=it
if __name__=='__main__':
 with cf.ThreadPoolExecutor(4) as ex:list(ex.map(get,ids.items()))