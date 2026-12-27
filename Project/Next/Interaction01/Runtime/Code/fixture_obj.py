"""A small original, asymmetrically notched solid for display-only smoke tests."""
from pathlib import Path
import argparse


def model():
    # Chamfered corners, a notch on the back edge, and tapered sides.
    ring = [(-10,-5),(-7,-8),(6,-8),(10,-4),(10,4),(6,8),(1,8),(-1,5),(-3,8),(-8,8),(-10,6)]
    n = len(ring)
    lines=['# Synthetic display-only OBJ. +X forward, +Y right, +Z up.']
    for z, scale in [(-2.5,1),(2.5,.88)]:
        for x,y in ring:
            lines.append(f'v {x*scale:.6f} {y*scale:.6f} {z:.6f}')
    lines.append('f '+' '.join(map(str,range(n,0,-1))))
    lines.append('f '+' '.join(map(str,range(n+1,2*n+1))))
    for i in range(n):
        a,b=i+1,(i+1)%n+1
        lines.append(f'f {a} {b} {b+n} {a+n}')
    return ('\n'.join(lines)+'\n').encode('ascii')


if __name__ == '__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('out',type=Path)
    out=cli.parse_args().out
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('xb') as handle:
        handle.write(model())
    print(out)
