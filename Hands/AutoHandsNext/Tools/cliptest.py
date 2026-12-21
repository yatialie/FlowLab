from record import *
def main(tag='Arcade',start=396,n=180):
 d=ROOT/'Review/ShortTest';d.mkdir(exist_ok=True)
 src=ROOT/'Data'/(tag+'.mp4')
 da=dict(np.load(ROOT/'Runs'/tag/'Final/Hands.npz'))
 print('Fields',sorted(da))
 sub={k:a[start:start+n] if a.ndim and len(a)==len(da['obs']) else a for k,a in da.items()}
 np.savez(d/'Hands.npz',**sub)
 pics=d/'Frames';pics.mkdir(exist_ok=True)
 for i in range(n):shutil.copyfile(ROOT/'Check/Game'/tag/f'{start+i:06d}.jpg',pics/f'{i:06d}.jpg')
 sample=d/'data.mp4'
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-ss',str(start/60),'-threads','2','-i',str(src),'-frames:v',str(n),'-c:v','libx264','-preset','veryfast','-threads','3','-crf','12',str(sample)],check=True)
 encode(sample,pics,d,'Check','BONEWORKS    /    60 fps',False)
 verify(sample,pics,d,'Check')
 print('OK',flush=True)
if __name__=='__main__':main()