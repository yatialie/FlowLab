from screenings import *
for name in sys.argv[1:]:
 result=verify(ROOT/'Data'/(name+'.mp4'),ROOT/'Check'/name,ROOT/'Review/HD',name)
 print('SYNC',name,result,flush=True)