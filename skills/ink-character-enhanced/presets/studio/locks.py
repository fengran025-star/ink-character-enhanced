"""Spine sections, volume rails, surface fibres and export-only row reduction."""
import math
from math import sin, cos, pi
from mathutils import Vector

section=[(-1,0),(-.95,.44),(-.68,.89),(-.12,1.09),(.49,.98),(.88,.63),(1,0),(.84,-.53),(.19,-.87),(-.62,-.69),(-.93,-.29)]
tiny=[(-1,0),(-.7,.83),(.25,1.06),(.94,.57),(1,0),(.49,-.86),(-.59,-.73)]
def clamp(x,a=0.,b=1.):return min(b,max(a,x))
def blend(a,b,u):return a+(b-a)*u
def eased(a,b,x):
    t=clamp((x-a)/(b-a));return t*t*(3.-2.*t)


def lock_rows(cfg):
    """Input [X,Y,Z,halfX,halfZ,thickness] per cross section, on the positive side."""
    seq = cfg["rows"]
    if len(seq) < 3 or any(len(v) != 6 or v[5] <= 0 or not all(map(math.isfinite, v)) for v in seq):
        raise ValueError("Each lock needs at least 3 rows with positive thickness")
    mode = cfg.get("normal", "radial")
    if mode not in {"radial", "positive", "negative"}:
        raise ValueError("Unknown normal policy")
    frames = None
    if 'flow' in cfg:
        from transport import sections
        proposal = sections({"normal":"radial", "pivot":215., **cfg})
        frames = proposal['frames']
        if proposal['flags']:
            print('Inspect authored roll', proposal['name'], proposal['flags'])
    pts = [Vector(c[:3]) for c in seq]
    rows = []
    for j, p in enumerate(pts):
        t = (pts[min(j+1, len(pts)-1)]-pts[max(0, j-1)]).normalized()
        b = Vector((seq[j][3], 0., seq[j][4]))
        b -= t*b.dot(t)
        normal = t.cross(b).normalized()
        if normal.length < .99:
            raise ValueError(f"Degenerate span at row {j}")
        if mode == "negative" or (mode == "radial" and
                normal.dot(Vector((p.x, min(0., p.y-cfg.get("pivot", 215.)), p.z))) < 0):
            normal = -normal
        if frames is not None:
            b = Vector(frames[j]['width_axis'])
            normal = Vector(frames[j]['normal'])
        thick = seq[j][5]
        # Opt-in roll and minimum return depth of the historical side locks.
        if "roll" in cfg:
            f = j/(len(pts)-1)
            twist = cfg["roll"]*sin((f-.18)*pi*1.19)*eased(.11, .72, f)
            width, axis = b.length, b.normalized()
            normal, axis = (normal*cos(twist)-axis*sin(twist),
                            axis*cos(twist)+normal*sin(twist))
            thin = eased(.47, .96, f)
            thick = max(thick, width*(.358+.196*thin))
            b = axis*width*(1.-thin*.21)
        rows.append([p+b*u+normal*(thick*h) for u, h in (tiny if cfg.get("small") else section)])
    return rows


def loft(rows):
    """Same index order at every ring, including closed return and two caps."""
    n = len(rows[0])
    verts, faces, uvs = [], [], []
    front = 4 if n == 7 else 6
    for j, row in enumerate(rows):
        for i, (p, (u, _)) in enumerate(zip(row, tiny if n == 7 else section)):
            verts.append(p)
            uvs.append((.4+.395*u if i <= front else .80+.19*(i-front)/(n-front), j/(len(rows)-1)))
            if j:
                a, b = j*n+i, j*n+(i+1) % n
                faces.append([a-n, a, b, b-n])
    faces += [list(range(n))[::-1], list(range(len(verts)-n, len(verts)))]
    return verts, faces, uvs


def fibres(rows, name, s, accents, full=False):
    nrow, ncol = len(rows), len(rows[0])
    coords = [p for row in rows for p in row]
    for spec in accents:
        if len(spec) != 7 or not 0 <= spec[0] < spec[1] <= 1 or spec[-1] <= 0:
            raise ValueError("Expected [lo, hi, A, B, C, rise, breadth]")
    # Uniform cubic basis on a periodic cross-section; end clamped
    # longitudinally. This is also the interior limit of the parent.
    def span(u):
        k=math.floor(u);t=u-k;a=1.-t
        return [(k-1,a*a*a/6.),(k,(4.-6.*t*t+3.*t**3)/6.),(k+1,(4.-6.*a*a+3.*a**3)/6.),(k+2,t*t*t/6.)]
    def pos(u,v):
        p=Vector()
        for j,b in span(v):
            at=min(nrow-1,max(0,j))*ncol
            for i,a in span(u):p+=coords[at+i%ncol]*(a*b)
        return p
    vertices=[];faces=[];uv=[]
    sides=6 if full else 4
    for number,(lo,hi,A,B,C,rise,breadth) in enumerate(accents):
        count=max(18,min(52,math.ceil((hi-lo)*nrow*2.2))) if full else max(11,min(23,math.ceil((hi-lo)*nrow*.98)))
        strip=[]
        lateral=math.sin((number+1)*45.257+len(name)*13.52+s*1.48)
        for j in range(count+1):
            t=j/count;r=1.-t
            row=(lo+(hi-lo)*t)*(nrow-1)
            u=r*r*A+r*t*(4*B-A-C)+t*t*C+lateral*.13*sin(2.*pi*t)
            p=pos(u,row)
            dx=pos(u+.011,row)-pos(u-.011,row)
            dy=pos(u,row+.011)-pos(u,row-.011)
            N=dx.cross(dy).normalized()
            radial=p-pos((u+ncol*.5)%ncol,row)
            if N.dot(radial)<0:N*=-1
            lift=rise*pow(max(0,sin(pi*t)),.84)
            lift*=(1.+lateral*.215*sin(7.8*t))
            lift-=(2.7 if hi<.96 else 1.45)*(1.-eased(.0,.18,t)*eased(1.,.82,t))
            p+=N*lift
            strip.append((p,N))
        off=len(vertices)
        for j,(p,N) in enumerate(strip):
            t=j/count
            h=(strip[min(j+1,count)][0]-strip[max(0,j-1)][0]).normalized()
            tangent=N.cross(h).normalized()
            bitangent=h.cross(tangent).normalized()
            r=breadth*(.046+.954*max(0.,sin(t*pi))**.51)*(.66+.34*eased(.98,.46,t))
            for i in range(sides):
                phi=i*math.tau/sides
                vertices.append(p+r*(tangent*(1.24*cos(phi))+bitangent*(.79*sin(phi))))
                uv.append(((number+.08+.82*i/(sides-1))/len(accents),t))
                if j:
                    a=off+sides*j+i;b=off+sides*j+(i+1)%sides
                    faces.append([a-sides,b-sides,b,a])
        faces.extend([list(range(off,off+sides))[::-1],list(range(len(vertices)-sides,len(vertices)))])
    return vertices, faces, uv


def smooth_rails(rows):
    # One historical fairing pass. Keep endpoints.
    smooth = []
    for j, row in enumerate(rows):
        prev, nxt = rows[max(0, j-1)], rows[min(len(rows)-1, j+1)]
        amt = 0. if j in (0, len(rows)-1) else .145
        smooth.append([p+amt*(q+r-2.*p) for p, q, r in zip(row, prev, nxt)])
    return smooth


def retained(rows, region, metres):
    """Select complete rings on a copy. pts in metres, limits in mm."""
    if region not in {"keep", "framing", "under-ear", "back"}:
        raise ValueError("Unknown reduction group")
    nc = len(rows[0])
    pts = [p*metres for row in rows for p in row]
    N = len(rows)
    if N < 17 or region == "keep":
        return list(range(N))
    framing = region in {"framing", "under-ear"}
    limit = .147 if framing else .332
    height = 11.32 if region == "under-ear" else 13.32 if framing else 18.67
    score=[]
    for row in range(2,N-2):
        delta=0.
        step=0.
        for i in range(row*nc,(row+1)*nc):
            a,b,c=pts[i-nc],pts[i],pts[i+nc]
            d=c-a
            u=(b-a).dot(d)/max(1e-14,d.dot(d))
            delta=max(delta,(b-a-d*max(0.,min(1.,u))).length*1000)
            step=max(step,d.length*1000)
        if delta<=limit and step<=height:score.append((delta,row))
    drop=set()
    for err,row in sorted(score):
        if row-1 not in drop and row+1 not in drop:drop.add(row)
    return [j for j in range(N) if j not in drop]
