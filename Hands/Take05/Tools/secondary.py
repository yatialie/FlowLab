from screen import *
side=Path(sys.argv[2])
assert len(list(side.glob('*.jpg')))==180
p=pipe('Letter-Low.mp4',1920,1080,15)
for i in range(180):
 a=cv2.imread(str(side/f'{i:05d}.jpg'))
 assert a.shape==(1080,1920,3)
 p.stdin.write(a.tobytes())
 if i in [30,71,84,116,140,151,163,179]:cv2.imwrite(str(out/'Checks'/f'Low-{i:03d}.jpg'),a,[1,95])
done(p);print('LOW OK',flush=True)