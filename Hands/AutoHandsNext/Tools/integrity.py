from publish import *
checks=OUT/'Checks'
root=R.parent/'weights'
models={}
for line in (root/'SHA256SUMS').read_text().splitlines():
 h,n=line.split()
 p=root/n
 if p.is_file():
  value=sha(p);assert value==h
  models[n]=dict(bytes=p.stat().st_size,sha256=value)
print('Verified',len(models),'model files',flush=True)
sources={}
for key in ALL+['Cases','Crochet']:
 p=R/'Data'/(key+('.webm' if key=='Crochet' else '.mp4'));entry=dict(bytes=p.stat().st_size,sha256=sha(p))
 if key!='Crochet':
  entry['source']='test/'+({**SOURCES,'Cases':'sleeve_unsleeve_cards/2'})[key]+'.mp4'
  entry['referenceSha256']=sha(R/'Bench'/(key+'.hdf5'))
 else:entry['source']='https://commons.wikimedia.org/wiki/File:How_to_crochet_sl_st_turning_into_ch.webm'
 sources[key]=entry
(checks/'Sources.json').write_text(json.dumps(dict(recognition=models,inputs=sources),indent=1))
print('Verified',len(sources),'input checksums')