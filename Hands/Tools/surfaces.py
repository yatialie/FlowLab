from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
def download(pair):
    id,m=pair
    f=id+'_'+m+'_2k.jpg'
    r=requests.get('https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/'+id+'/'+f,timeout=100)
    print(f,len(r.content),r.status_code,flush=True)
    if r.status_code==200 and r.content.startswith(b'\xff\xd8'):Path('Source/'+f).write_bytes(r.content)
with ThreadPoolExecutor(4) as e:list(e.map(download,[(i,m) for i in ['wood_table_worn','blue_plaster_weathered'] for m in ['diff','nor_gl','rough']]))
