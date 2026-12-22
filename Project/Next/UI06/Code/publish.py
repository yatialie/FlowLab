"""Write the local review only. Media never leaves the computer."""
from pathlib import Path
import sys,json,csv,shutil
root=Path(__file__).resolve().parent
out,manny,dest=map(Path,sys.argv[1:4])
assert (dest/'FlowLab-Dual-LiDAR.mp4').is_file()
rows=list(csv.DictReader((out/'PairFrames.csv').open(encoding='utf-8-sig')))
assert len(rows)==675
keys=['missing','A','A+B','A-verified-by-B','B-inferred-wrist']
tracks={key[0]:''.join(str(keys.index(row[key])) for row in rows) for key in ['left','right']}
html=(root/'review.html').read_text(encoding='utf-8').replace('__TRACKS__',json.dumps(tracks))
(dest/'Review.html').write_text(html,encoding='utf-8')
for a,b in [(out/'PairFrames.csv',dest/'PairFrames.csv'),(out/'Pair.json',dest/'Pair.json'),(manny/'Compare.mp4',dest/'Manny.mp4')]:
    shutil.copyfile(a,b)
