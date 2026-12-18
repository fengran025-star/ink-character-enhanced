"""Prepare 11 hand poses from a caller-supplied palm and finger chains.
Blender Python, centimetres, wrist at origin, fingers along local +Y.
"""
import argparse
import json
import math
import sys
from pathlib import Path
from math import radians
from mathutils import Vector as V, Matrix as M

def unit(k):return max(0,min(1,k))
def smooth(a,b,x):
    f=unit((x-a)/(b-a))
    return f*f*(3-2*f)

# Five rows per pose, in order index, middle, ring, little, thumb.
# Abduction, MCP, PIP, DIP. The thumb includes CMC opposition.
drawings={
'relax': [(6,7,14,9),(2,9,19,12),(-2,12,22,14),(-7,16,27,18),(21,30,12,9)],
'rest':  [(1,15,26,8),(1,11,27,11),(-1,11,28,12),(-3,12,31,17),(19,14,18,9)],
'palm':  [(-1.4,4,15,8),(-.2,5,16,8),(.8,6,18,11),(2.36,13,24,13),(19,1,9,11)],
'fold':  [(-.8,6,14,9),(.1,9,19,12),(1,12,23,15),(1.4,16,28,18),(11,24,12,12)],
'clasp': [(-2,9,30,25),(0,11,36,26),(1,14,41,27),(2.1,19,46,31),(23,21,15,13)],
'cup':   [(8,17,34,22),(2,18,35,22),(-3,22,42,20),(-10,28,48,23),(14,43,34,24)],
'wave':  [(12,-4,7,5),(3,-3,5,7),(-4,1,6,4),(-13,4,12,12),(33,21,8,9)],
'point': [(4,1,5,8),(1,49,71,40),(-2,53,75,39),(-5,54,78,38),(18,29,37,31)],
'peace': [(17,4,6,6),(-9,2,8,9),(-5,55,72,42),(-8,58,76,36),(14,30,35,31)],
'brush': [(7,3,14,8),(1,4,17,11),(-3,6,21,10),(-8,11,27,14),(21,33,17,14)],
'grip':  [(3,46,71,39),(1,49,70,38),(-1,52,70,36),(-5,54,71,37),(17,28,40,31)]
}

def solve(positions, digit, chains, poses=drawings):
    def point(v):
        if len(v)!=3 or not all(map(math.isfinite,v)):
            raise ValueError("Expected finite XYZ in cm")
        return V(v)
    p=[point(v) for v in positions]
    if not p or len(p)!=len(digit) or any(k not in {-1,0,1,2,3,4} for k in digit):
        raise ValueError("Give one digit index (-1 through 4) per vertex")
    parts={i:j for i,j in enumerate(digit) if j!=-1}
    if set(parts.values())!=set(range(5)):
        raise ValueError("Use all five digit indices")
    joints=[[point(v) for v in chain] for chain in chains]
    if len(joints)!=5 or any(len(c)!=4 or any((b-a).length<1e-6 for a,b in zip(c,c[1:])) for c in joints):
        raise ValueError("Provide five sets of four ordered, distinct joint points")
    if any(len(spec)!=5 or any(len(v)!=4 or not all(map(math.isfinite,v)) for v in spec) for spec in poses.values()):
        raise ValueError("Expected five angle tuples per pose")
    def R(a,axis):return M.Rotation(radians(a),3,axis)
    def rig(k,spec):
        spread,a,b,c=spec
        basis=R(-spread,'Z')
        pivot=joints[k]
        target=pivot[0].copy()
        if k<4:
            rots=[basis@R(a,'X'),basis@R(a+b,'X'),basis@R(a+b+c,'X')]
        else:
            basis=R(-spread,'Z')@R(-26,'Y')
            rots=[basis@R(8+a*.62,'X')@R(-24,'Z'),basis@R(a,'X')@R(-8+b*.64,'Z'),basis@R(a+9,'X')@R(b*.66+c,'Z')]
        out=[]
        for j,rot in enumerate(rots):
            u=pivot[j];v=pivot[j+1]
            diff=v-u
            forward=V((0,1,0))
            axis=diff.normalized().rotation_difference(forward).to_matrix()
            T=rot@axis
            out.append((T,target-T@u))
            target=target+T@diff
        return out
    def hand(name,i):
        if i not in parts:return p[i]
        k=parts[i]
        point=p[i]
        piv=joints[k]
        chain=frames[name][k]
        result=point.copy()
        for j,(matrix,t) in enumerate(chain):
            direction=(piv[j+1]-piv[j]).normalized()
            dist=(point-piv[j]).dot(direction)
            range_=[1.18,.64,.48][j]
            if j==0 and k==4:range_=1.65
            a=smooth(-range_*(1.23 if j==0 else 1),range_,dist)
            result=result.lerp(matrix@point+t,a)
        return result
    frames={key:[rig(k,g) for k,g in enumerate(vals)] for key,vals in poses.items()}
    return {name:[list(hand(name,i)) for i in range(len(p))] for name in frames}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('input',type=Path)
    parser.add_argument('output',type=Path)
    opts=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    d=json.loads(opts.input.read_text(encoding='utf-8-sig'))
    output=solve(d['positions'],d['digit'],d['chains'],d.get('poses',drawings))
    with opts.output.open('x',encoding='utf-8') as stream:
        json.dump(output,stream,allow_nan=False,separators=(',',':'))
