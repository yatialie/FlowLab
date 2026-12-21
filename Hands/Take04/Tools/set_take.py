from pathlib import Path
base=Path('C:/FlowLab/Hands/Take04/Tools')
for filename in ('import_take','stage'):
 run=base/(filename+'.py')
 exec(compile(run.read_text(encoding='utf-8'),str(run),'exec'),{'__file__':str(run),'__name__':'__main__'})