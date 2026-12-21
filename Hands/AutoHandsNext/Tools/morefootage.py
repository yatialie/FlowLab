from pathlib import Path
import requests,concurrent.futures as cf,time,sys,json,subprocess as sp
root=Path(__file__).resolve().parents[1]
def archive(tag,q):
 try:
  r=requests.get('https://archive.org/advancedsearch.php',params={'q':q+' AND mediatype:movies','fl[]':['title','identifier','licenseurl','description'],'rows':80,'page':1,'output':'json'},timeout=25)
  print(tag,r.status_code)
  data=r.json()['response']['docs'];(root/'Data'/(tag+'.json')).write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
  print(tag,len(data),str([(x['identifier'],x.get('title','')[:40]) for x in data][:6])[:430])
 except Exception as e:print(tag,str(e)[:100])
def index(k):
 p=root/'Bench'/(k+'.headers')
 cmd=['curl.exe','-sSIL','--max-time','50','--retry','1','https://ml-site.cdn-apple.com/datasets/egodex/'+k+'.zip','-o',str(p)]
 sp.run(cmd);print(k,[l for l in p.read_text().splitlines() if l.lower().startswith(('content-length','accept-ranges','http/'))])
def sample(tag,url):
 try:
  r=requests.get(url,timeout=25);print(tag,r.status_code,len(r.content))
  (root/'Data'/(tag+'.html')).write_bytes(r.content)
 except Exception as e:print(tag,str(e)[:66])
with cf.ThreadPoolExecutor(5) as c:
 for tag,q in [('climb','title:("The Climb" AND ("VR" OR "Oculus"))'),('vrhands','title:("hand simulator")'),('boneworks','title:("boneworks")'),('xus','creator:"Xusder" AND (title:(VR) OR title:(HTC))'),('vrchat','title:("Hand tracking" AND "Quest")'),('fpsx','title:("Dishonored" AND ("playthrough" OR "walkthrough" OR "gameplay"))'),('mirror','title:("Mirrors Edge" AND ("playthrough" OR "walkthrough" OR "gameplay"))')]:
  c.submit(archive,tag,q)
