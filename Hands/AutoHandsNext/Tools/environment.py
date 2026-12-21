from pathlib import Path
for name in ['materials','stage']:
 p=Path(__file__).resolve().with_name(name+'.py')
 exec(compile(p.read_text(encoding='utf8'),str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})