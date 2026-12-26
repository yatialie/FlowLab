"""Read declared presentation timestamps of each local desktop movie. Keep display order."""
from library import *
from concurrent.futures import ThreadPoolExecutor
P9=ROOT/'Reference/P9'
def measure(p):
    probe=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name,nb_frames:packet=pts_time','-of','json',str(p)],creationflags=sp.CREATE_NO_WINDOW))
    desc=probe['streams'][0]
    assert desc['codec_name']=='h264',p
    pts=sorted(float(t['pts_time']) for t in probe['packets'])
    assert len(pts)==int(desc['nb_frames']) and (np.diff(pts)>0).all(),p
    return [p.relative_to(P9).as_posix(),[round(t-pts[0],6) for t in pts]]
if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:
        q=dict(pool.map(measure,sorted(P9.glob('*/*.mp4'))))
    assert len(q)==124
    save(ROOT/'Audit/movies.json',q)
    print(len(q))
