"""Numerical camera checks shared by Blender and plain Python consumers."""
import math

TOLERANCE=1.e-6


def valid_clip(value):
    if not isinstance(value,(tuple,list)) or len(value)!=4:
        return False
    if any(not isinstance(r,(tuple,list)) or len(r)!=4 or
           any(type(n) not in (int,float) or not math.isfinite(n) for n in r) for r in value):
        return False
    # Reject collapsed homogeneous transforms without requiring NumPy in the review CLI.
    rows=[list(r) for r in value]
    for col in range(4):
        pivot=max(range(col,4),key=lambda k:abs(rows[k][col]))
        if abs(rows[pivot][col])<=1.e-15:
            return False
        rows[col],rows[pivot]=rows[pivot],rows[col]
        for j in range(col+1,4):
            factor=rows[j][col]/rows[col][col]
            rows[j]=[a-b*factor for a,b in zip(rows[j],rows[col])]
    return True


def compatible(a,b):
    if not (valid_clip(a) and valid_clip(b)):
        return False
    return all(abs(x-y)<=TOLERANCE*(1+max(abs(x),abs(y)))
               for u,v in zip(a,b) for x,y in zip(u,v))
