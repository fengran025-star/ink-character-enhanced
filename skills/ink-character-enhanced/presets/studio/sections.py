"""Build editable transverse head rings in Blender. Drawing space is X/right, Y/down, Z/front."""
import math
import mathutils
from mathutils import Vector

RAKES = [0, 7, 16, 29, 43, 60, 78, 96, 115, 130, 141, 152]


def drawing(path):
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.partition("#")[0].strip()
        if not line:
            continue
        values = list(map(float, line.split()))
        if not all(map(math.isfinite, values)):
            raise ValueError(f"{path.name}:{i} has nonfinite coordinates")
        yield values


def load_rings(config, folder):
    strokes = []
    for y, *pairs in drawing(folder / config["profile"]):
        if len(pairs) != 44 or pairs[0] != 0 or pairs[-2] != 0:
            raise ValueError("Expected y and 22 x,z pairs, both ends at x=0")
        if any(x <= 0 for x in pairs[2:-2:2]):
            raise ValueError("Draw one half, with all interior X > 0")
        if strokes and y <= strokes[-1][0][1]:
            raise ValueError("Rows must be ordered from the crown to the chin")
        strokes.append([(x, y, z) for x, z in zip(pairs[::2], pairs[1::2])])
    if len(strokes) < 3:
        raise ValueError("Supply at least three rings")
    rakes = config.get("rakes", RAKES)
    if len(rakes) < 2 or rakes[0] != 0 or any(a >= b for a, b in zip(rakes, rakes[1:])):
        raise ValueError("rakes must increase from zero")
    depths = {}
    if config.get("sockets"):
        for y, *h in drawing(folder / config["sockets"]):
            if y in depths or y not in {r[0][1] for r in strokes} or len(h) != len(rakes):
                raise ValueError(f"Unmatched or duplicate socket row {y}")
            depths[y] = h
    basis = config.get("basis", "drawn")
    if basis not in {"drawn", "fixed", "live"}:
        raise ValueError("basis must be drawn, fixed or live")
    if basis == "drawn":
        if depths or config.get("ears"):
            raise ValueError("sockets and ears require the historical drawing basis")
        return strokes
    if not depths:
        raise ValueError("fixed/live require socket depth rows")
    return shape(strokes, rakes, depths, basis == "fixed")


def shape(rows, rakes, depths, static):
    # Historical drawing basis only. These offsets are not anatomical constants.
    def drawn(x,values):
        j=next((i for i,q in enumerate(rakes[1:]) if x<=q),len(rakes)-2)
        u=min(1.,(x-rakes[j])/(rakes[j+1]-rakes[j]))
        return (1.-u)*values[j]+u*values[j+1]
    # Leave the covered occipital bone underneath the scalp. This
    # correction stops at the superior temporal line, before the brows.
    def back_of_skull(x,y,z):
        def smooth(a,b,v):
            u=min(1.,max(0.,(v-a)/(b-a)));return u*u*(3.-2.*u)
        q=smooth(340.,217.,y)*smooth(94.,-92.,z)
        q+=.42*smooth(290.,195.,y)*smooth(160.,26.,z)*(1.-q)
        def t(a,b,u):return smooth(a,b,u)
        brow=t(72,145,abs(x))*t(76,154,y)*t(333,241,y)*t(24,128,z)
        z=z*(1.-.107*q)-30.4*brow
        if y in depths:
            blend=t(98,156,y)*t(470,417,y)*t(102,159,z)
            # The live orbit retains the earlier profile.net rake through
            # the far canthus. A steep temporal return there is required
            # for the far lid to end on the silhouette. Keep the neutral
            # socket treatment on the standalone mesh without camera poses.
            if not static:
                blend*=.25*t(395.,458.,y)
            z+=blend*(drawn(abs(x),depths[y])-z)
        if static:
            # The neutral orbital shelf is a continuous return at the
            # temporal end of the aperture. It still occludes with no rig.
            socket=t(182.,253.,y)*t(425.,347.,y)*t(76.,124.,z)
            brow=t(128.,293.,y)*t(457.,354.,y)*t(75.,123.,z)
            plane=-12.03*t(18.,96.,x)*t(129.,112.,x)
            z+=25.81*brow*math.exp(-((x-129.7)/9.6)**2)*t(138.,129.,x)
            z+=socket*plane
            cheek=t(285.,384.,y)*t(461.,391.,y)*t(38.,86.,x)*t(144.,117.,x)*t(71.,153.,z)
            z+=8.56*cheek
            # Round the osseous ridge at the nose root and make the
            # transitional nasal accent legible without a live camera.
            z+=4.69*t(221.,283.,y)*t(368.,337.,y)*t(37.,2.,x)*t(174.,205.,z)
        # A continuous frontal plane from the hairline, through the brows,
        # to the glabella. Fair the profile IN the cage; the high point of
        # the forehead should not be a separate ball above the sockets.
        # Differences are in drawing units (0.565 mm); no eye vertices move.
        plane={124:3.45,168:11.05,204:14.22,231:11.43,250:8.96,266:3.99,281:.46}
        arch=plane.get(y,0.)*(1.-.92*t(63.,137.,x))*t(54.,147.,z)
        middle={250:.74,266:3.14,281:3.65,298:1.67}.get(y,0.)
        z-=arch+middle*t(48,4,x)
        # Slope from ear to chin. Follow the mandible towards the
        # neck on its underside, maintaining a rounded point at centre.
        a=t(396.,500.,y)
        # Fair out the change of slope just below the corners of the smile.
        # Tangent along the lip, oblique section and base of the chin.
        soft=math.exp(-((y-449.4)/18.9)**2)*t(6,43,x)*t(38,150,z)
        x-=(2.47 if static else .68)*soft
        z-=(3.66 if static else .26)*soft
        x*=1.-a*((.009+.158*t(430.,504.,y)) if static else .018)
        z+=(3.71 if static else 1.67)*t(374.,429.,y)*t(489.,428.,y)*t(8.,68.,x)*t(39,113,z)
        y-=18.1*t(343.,521.,y)*t(-45,34,z)+a*4.04*t(190,26,z)
        # Very small malar fullness. The first 29 drawing units either
        # side of the profile keep their original nose and lip planes.
        cheek=t(319,405,y)*t(494,434,y)*t(21,92,x)*t(20,115,z)
        x+=4.48*cheek
        z+=1.89*cheek
        # Soften the lower corner of the chin without scaling its tip.
        x+=2.02*t(429,481,y)*t(501,480,y)*t(4,38,x)*t(48,146,z)
        height=4.17*t(367,495,y)*t(71,167,z)
        y-=height
        return x*(1.-.088*q),y,z
    rows=[[back_of_skull(*v) for v in ring]for ring in rows]
    # Fair neighbouring cross sections in the actual point cage. Sample
    # by arc station, with nonuniform ring spacing. Fitting a quadratic
    # reproduces smooth planar and bowed areas without flattening them.
    # Pin the eye band, bridge, mouth centre and pinna boundary.
    def refine(strokes):
        def fade(a,b,k):
            t=min(1.,max(0.,(k-a)/(b-a)));return t*t*(3.-2.*t)
        raw=[r[0][1] for r in strokes]
        support=[.5*(raw[min(len(raw)-1,j+1)]-raw[max(0,j-1)]) for j in range(len(raw))]
        out=[list(row) for row in strokes]
        for j,row in enumerate(strokes):
            y=raw[j]
            if y<100 or y>491:continue
            for i,(x,h,z) in enumerate(row):
                if i>14:continue
                brow=fade(109,169,y)*fade(292,243,y)*fade(55,99,x)*fade(57,131,z)
                cheek=fade(304,364,y)*fade(476,439,y)*fade(27,63,x)*fade(36,128,z)
                chin=fade(400,443,y)*fade(493,471,y)*fade(9,29,x)*fade(20,159,z)
                weight=max(.74*brow,.79*cheek,.84*chin)
                if weight<.001:continue
                sigma=27 if y<300 else 21 if y<414 else 14 if y<446 else 10
                moments=[0.]*5
                sums=[Vector() for _ in range(3)]
                for k,v in enumerate(raw):
                    t=(v-y)/sigma
                    if abs(t)>2.83:continue
                    q=Vector(strokes[k][i])
                    f=support[k]*math.exp(-.5*t*t)
                    for c in range(5):
                        moments[c]+=f
                        if c<3:sums[c]+=q*f
                        f*=t
                M=mathutils.Matrix([moments[k:k+3] for k in range(3)])
                m=M.inverted()[0]
                diff=sum((q*mu for q,mu in zip(sums,m)),Vector())-Vector((x,h,z))
                out[j][i]=(x+weight*max(-2.65,min(2.65,diff.x)),h,z+weight*max(-3.26,min(3.26,diff.z)))
        return out
    return refine(rows)


def draw_space(x,y,z):
    return x,y,1100.-z/1.045

# Conchal bowl and free helix drawn from the side sheet. z runs -backwards.
# In each outline start at the notch at the front, up over the arc, then
# back under the lobe. The smaller contours are relief, not decals.
earLoft=[
  [(10,317),(5,303),(-5,292),(-19,282),(-37,277),(-52,280),(-65,290),(-74,305),(-78,324),(-76,340),(-71,352),(-61,368),(-48,380),(-34,392),(-19,401),(-6,405),(6,403),(16,394),(21,380),(21,363),(18,353),(10,345),(12,332)],
  [(4,316),(-2,303),(-11,294),(-22,287),(-37,283),(-49,285),(-61,295),(-69,310),(-72,324),(-69,338),(-66,350),(-57,363),(-45,374),(-33,386),(-20,394),(-7,397),(3,395),(10,388),(13,377),(12,365),(9,355),(4,346),(6,333)],
  [(-2,317),(-7,308),(-15,301),(-26,294),(-37,292),(-46,295),(-53,301),(-59,313),(-62,325),(-60,338),(-55,350),(-50,357),(-38,367),(-27,377),(-16,381),(-6,385),(1,382),(5,376),(7,370),(6,364),(4,357),(0,351),(1,335)],
  [(-7,317),(-11,310),(-18,304),(-27,299),(-37,298),(-44,301),(-50,308),(-54,316),(-55,325),(-54,336),(-49,346),(-43,355),(-35,363),(-23,369),(-14,372),(-6,378),(-2,377),(1,373),(2,369),(0,363),(-3,360),(-6,351),(-5,335)],
  [(-7,320),(-13,315),(-20,313),(-28,310),(-33,307),(-38,307),(-44,313),(-47,321),(-48,328),(-46,337),(-41,346),(-36,353),(-29,358),(-22,362),(-13,365),(-7,371),(-5,371),(-3,369),(-4,366),(-7,363),(-10,359),(-11,350),(-7,338)],
  [(-9,325),(-14,326),(-20,327),(-24,327),(-28,326),(-33,324),(-37,324),(-39,328),(-40,334),(-38,341),(-35,347),(-31,351),(-26,354),(-21,355),(-16,357),(-13,361),(-11,361),(-10,359),(-12,356),(-13,353),(-14,349),(-12,345),(-9,339)]
]

def sew_pinna(s,rows,top,bottom,start,end,n,vs,fs,chart):
    def ease(a,b,v):
        k=max(0.,min(1.,(v-a)/(b-a)))
        return k*k*(3.-2.*k)
    def pick(row,z):
        for (x,_,u),(X,_,v) in zip(row,row[1:]):
            if u>=z>=v:return x+(X-x)*(z-u)/min(-.001,v-u)
        return row[16][0]
    def at_surface(z,y):
        for j,r in enumerate(rows[:-1]):
            if r[0][1]<=y<=rows[j+1][0][1]:
                k=(y-r[0][1])/(rows[j+1][0][1]-r[0][1])
                return pick(r,z)*(1.-k)+pick(rows[j+1],z)*k
        return 0.
    def at(row,t):
        i=int(t);k=t-i
        return Vector(row[i%len(row)]).lerp(Vector(row[(i+1)%len(row)]),k)
    sid=lambda a,b:b*n+(s*a)%n
    bd=[sid(i,top)for i in range(start,end+1)]
    bd+=[sid(end,j)for j in range(top+1,bottom+1)]
    bd+=[sid(i,bottom)for i in range(end-1,start-1,-1)]
    bd+=[sid(start,j)for j in range(bottom-1,top,-1)]
    uvsteps=[1.,2.,3.29,4.47,5.41,
      5.9,6.81,7.74,8.54,9.29,9.81,10.19,10.46,10.76,11.18,11.79,12.42,13.04,
      13.86,15.02,16.56,17.56,
      18.02,18.61,19.13,19.44,19.68,19.93,20.23,20.53,21.01,21.66,22.19,23.]
    assert len(uvsteps)==len(bd)
    nu=len(bd)
    def pin(v,j,r):
        a=math.tau*j/nu
        chart[v]=(.5+s*.25+.236*r*math.cos(a),.126+.117*r*math.sin(a))
    for j,v in enumerate(bd):pin(v,j,1.)
    groups=[]
    prev=bd
    for layer in range(10):
        edge=[]
        for j,t in enumerate(uvsteps):
            # The rear rim lifts away from the scalp. At the front and
            # lower lobe the cartilage turns gradually into the cheek.
            z,y=at(earLoft[min(5,max(0,layer-3))],t)
            z=(z+29.)*.932-30.;y=(y-342.)*.938+342.6
            if layer<3:
                _,v,w=vs[bd[j]]
                rz=(1100.-w)*1.045
                # The attached lower and front sectors approach the face
                # monotonically. Only the free rear rim turns under itself.
                lift=ease(-13.,-59.,z)*ease(394.,368.,y)
                width=(.568,.315,.118)[layer]*(1.-lift)
                sten=(0.,.187,.109)[layer]*lift
                y+=width*(v-y)+sten*(343.-y)
                z+=width*(rz-z)+sten*(-21.-z)
                if layer==0 and lift>0:
                    y+=lift*.37*(v-y)
                    z+=lift*.37*(rz-z)
            if layer==9:
                z=(z+22)*.39-22.;y=(y-344)*.41+344
            k=ease(14.,-59.,z)
            back=ease(3.,-48.,z)*ease(410.,379.,y)
            root=at_surface(z,y)
            amt=(0.,.08,.53,.85,1.,.988,.79,.89,.61,.28)[layer]
            rise=(2.4+15.47*k-3.3*ease(357.,285.,y)*k)*amt
            edgeRelief=(0.,-.4,-1.31,0,1.9,2.66,-1.18,.62,-1.34,-2.71)[layer]
            x=root+rise+edgeRelief*(.11+.89*ease(13.,-25.,z))
            if layer==0:x=root
            a=len(vs)
            vs.append(draw_space(x*s,y,z))
            edge.append(a);groups.append(a)
            pin(a,j,(.918,.846,.763,.67,.558,.447,.337,.241,.145,.062)[layer])
        for j,v in enumerate(edge):
            h=(j+1)%nu
            fs.append((prev[j],prev[h],edge[h],v))
        prev=edge
    fs.append(tuple(prev))
    return groups


revisedEar=[
  [(10,317),(5,303),(-5,292),(-19,282),(-37,277),(-52,280),(-65,290),(-74,305),(-78,324),(-76,340),(-71,352),(-61,368),(-48,380),(-34,392),(-19,401),(-6,405),(6,403),(16,394),(21,380),(21,363),(18,353),(10,345),(12,332)],
  [(4,316),(-2,303),(-11,294),(-22,287),(-37,283),(-49,285),(-61,295),(-69,310),(-72,324),(-69,338),(-66,350),(-57,363),(-45,374),(-33,386),(-20,394),(-7,397),(3,395),(10,388),(13,377),(12,365),(9,355),(4,346),(6,333)],
  [(-2,317),(-7,308),(-15,301),(-26,294),(-37,292),(-46,295),(-53,301),(-59,313),(-62,325),(-60,338),(-55,350),(-50,357),(-38,367),(-27,377),(-16,381),(-6,385),(1,382),(5,376),(7,370),(6,364),(4,357),(0,351),(1,335)],
  [(-7,317),(-11,310),(-18,304),(-27,299),(-37,298),(-44,301),(-50,308),(-54,316),(-55,325),(-54,336),(-49,346),(-43,355),(-35,363),(-23,369),(-14,372),(-6,378),(-2,377),(1,373),(2,369),(0,363),(-3,360),(-6,351),(-5,335)],
  [(-7,320),(-13,315),(-20,313),(-28,310),(-33,307),(-38,307),(-44,313),(-47,321),(-48,328),(-46,337),(-41,346),(-36,353),(-29,358),(-22,362),(-13,365),(-7,371),(-5,371),(-3,369),(-4,366),(-7,363),(-10,359),(-11,350),(-7,338)],
  [(-9,325),(-14,326),(-20,327),(-24,327),(-28,326),(-33,324),(-37,324),(-39,328),(-40,334),(-38,341),(-35,347),(-31,351),(-26,354),(-21,355),(-16,357),(-13,361),(-11,361),(-10,359),(-12,356),(-13,353),(-14,349),(-12,345),(-9,339)]
]

def sew_revised(s,rows,top,bottom,start,end,n,vs,fs,chart):
    def ease(a,b,v):
        k=max(0.,min(1.,(v-a)/(b-a)))
        return k*k*(3.-2.*k)
    def pick(row,z):
        for (x,_,u),(X,_,v) in zip(row,row[1:]):
            if u>=z>=v:return x+(X-x)*(z-u)/min(-.001,v-u)
        return row[16][0]
    def surface(z,y):
        for j,r in enumerate(rows[:-1]):
            if r[0][1]<=y<=rows[j+1][0][1]:
                k=(y-r[0][1])/(rows[j+1][0][1]-r[0][1])
                return pick(r,z)*(1.-k)+pick(rows[j+1],z)*k
        return 0.
    def at(row,t):
        i=int(t);k=t-i
        return Vector(row[i%len(row)]).lerp(Vector(row[(i+1)%len(row)]),k)
    sid=lambda a,b:b*n+(s*a)%n
    bd=[sid(i,top)for i in range(start,end+1)]
    bd+=[sid(end,j)for j in range(top+1,bottom+1)]
    bd+=[sid(i,bottom)for i in range(end-1,start-1,-1)]
    bd+=[sid(start,j)for j in range(bottom-1,top,-1)]
    uvsteps=[1.,2.,3.29,4.47,5.41,
      5.9,6.81,7.74,8.54,9.29,9.81,10.19,10.46,10.76,11.18,11.79,12.42,13.04,
      13.86,15.02,16.56,17.56,
      18.02,18.61,19.13,19.44,19.68,19.93,20.23,20.53,21.01,21.66,22.19,23.]
    uvsteps=uvsteps[1:]+uvsteps[:1]
    uvsteps=uvsteps[1:]+uvsteps[:1]
    assert len(uvsteps)==len(bd)
    nu=len(bd)
    def pin(v,j,r):
        a=math.tau*j/nu
        chart[v]=(.5+s*.25+.236*r*math.cos(a),.126+.117*r*math.sin(a))
    for j,v in enumerate(bd):pin(v,j,1.)
    groups=[]
    prev=bd
    for layer in range(10):
        edge=[]
        for j,t in enumerate(uvsteps):
            # The rear rim lifts away from the scalp. At the front and
            # lower lobe the cartilage turns gradually into cheek surface.
            z,y=at(revisedEar[min(5,max(0,layer-3))],t)
            z=(z+29.)*.932-30.;y=(y-342.)*.938+342.6
            if layer<3:
                _,v,w=vs[bd[j]]
                rz=(1100.-w)*1.045
                # The attached lower and front sectors approach the face
                # monotonically. Only the free rear rim turns under itself.
                lift=ease(-13.,-59.,z)*ease(394.,368.,y)
                width=(.568,.315,.118)[layer]*(1.-lift)
                sten=(0.,.187,.109)[layer]*lift
                y+=width*(v-y)+sten*(343.-y)
                z+=width*(rz-z)+sten*(-21.-z)
                if layer==0 and lift>0:
                    y+=lift*.37*(v-y)
                    z+=lift*.37*(rz-z)
            if layer==9:
                z=(z+22)*.39-22.;y=(y-344)*.41+344
            k=ease(14.,-59.,z)
            back=ease(3.,-48.,z)*ease(410.,379.,y)
            root=surface(z,y)
            amt=(0.,.08,.53,.85,1.,.988,.79,.89,.61,.28)[layer]
            rise=(2.4+15.47*k-3.3*ease(357.,285.,y)*k)*amt
            edgeRelief=(0.,-.4,-1.31,0,1.9,2.5,-.82,.29,-1.1,-2.63)[layer]
            x=root+rise+edgeRelief*(.11+.89*ease(13.,-25.,z))
            if layer==0:x=root
            a=len(vs)
            vs.append(draw_space(x*s,y,z))
            edge.append(a);groups.append(a)
            pin(a,j,(.918,.846,.763,.67,.558,.447,.337,.241,.145,.062)[layer])
        for j,v in enumerate(edge):
            h=(j+1)%nu
            fs.append((prev[j],prev[h],edge[h],v))
        prev=edge
    # Fair only the inner relief. Leave the rim and its opening fixed.
    # The last concha loops carry unequal arc intervals, so solve across
    # the short spokes before subdividing. Keep both sides mirrored.
    for step in range(3):
        before=list(vs)
        for i in range(6,10):
            for j in range(nu):
                a=groups[i*nu+j]
                around=[(j-1)%nu,(j+1)%nu]
                support=[groups[i*nu+q]for q in around]+[groups[(i-1)*nu+j]]
                if i<9:support.append(groups[(i+1)*nu+j])
                w=(.094,.281,.395,.184)[i-6]
                vs[a]=tuple((1.-w)*v+w*sum(before[q][d]for q in support)/len(support)for d,v in enumerate(before[a]))
    fs.append(tuple(prev))
    return groups


def portrait_uv(mesh, rows, vs, used, maps):
    """Apply by loop after remapping and normal orientation. Preserve the rear seam."""
    m, n = mesh, 42
    lay=m.uv_layers.new(name='Portrait')
    for f in m.polygons:
       ring=[used[v]for v in f.vertices]
       is_patch=any(i>=len(rows)*n for i in ring)
       left=any(v%n>n//2 for v in ring)
       for l in f.loop_indices:
          v=used[m.loops[l].vertex_index]
          if is_patch:
              lay.data[l].uv=maps[v]
              continue
          i=v%n;j=v//n
          a=min(i,n-i)/(n*.5)
          y=rows[j][0][1]
          sx=-1 if left else 1
          u=.5+sx*.489*a**.839
          if len(f.vertices)==n:
              x,z,depth=vs[v]
              u=.92+x*.00183;y=13-(depth-1100)*.16 if not j else 519-(depth-932)*.75
          lay.data[l].uv=(u,1-(y+2)/730.)


def closed_head(config, folder, with_chart=False):
    rows = load_rings(config, folder)
    n = 42
    vs, fs, chart = [], [], {}
    ears = config.get("ears", False)
    variant = config.get("ear_fit", "revised")
    if variant not in ("early", "revised"):
        raise ValueError("ear_fit must be early or revised")
    sewing = sew_pinna
    top, bottom, start, end = 9, 22, 15, 19
    if ears and variant == "revised":
        if len(rows) < 25 or any(abs(row[14][2]-row[15][2]) < 1e-8 for row in rows[7:25]):
            raise ValueError("Revised ear seam needs 25 rows and separate depth at columns 14,15")
        sewing = sew_revised
        top, bottom, start, end = 8, 23, 15, 17
        # Keep the temporal seam ahead of the lobe. The neighbouring
        # longitudinal rows retain their fitted cheek positions. Place the
        # seam on the interpolated cheek line instead of projecting ear
        # vertices through the previous, recessed boundary.
        for j in range(7,25):
            row=rows[j]
            x,y,z=row[15]
            a,b,c=row[14]
            front=[19,20,21,21,22,23.3,24.8,25.4,25.74,25.9,26.1,25.94,25.35,24.9,24.6,24.2,23.35,22.86][j-7]
            u=min(.91,max(.0,(front-z)/(c-z)))
            row[15]=(x+(a-x)*u,y+(b-y)*u,z+(c-z)*u)
    if ears and (len(rows) <= bottom + 1 or rows[top][0][1] >= 342 or rows[bottom][0][1] <= 342):
        raise ValueError("Ear border requires matching temporal stations from rows 9 to 22")
    for j, row in enumerate(rows):
        loop = row + [(-x, y, z) for x, y, z in row[-2:0:-1]]
        for i, (x, y, z) in enumerate(loop):
            vs.append(draw_space(x, y, z))
            if j == 0 or (ears and top < j <= bottom and start <= min(i, n-1-i) < end):
                continue
            a, b = j*n+i, j*n+(i+1) % n
            fs.append((a-n, a, b, b-n))
    fs += [list(range(n)), list(range(len(vs)-n, len(vs)))[::-1]]
    groups = {}
    if ears:
        for sign, side in [(1, "L"), (-1, "R")]:
            groups["Helix."+side] = sewing(sign, rows, top, bottom, start, end, n, vs, fs, chart)
    used = sorted({i for f in fs for i in f})
    idx = {v: k for k, v in enumerate(used)}
    coords = [(vs[i][0], vs[i][1], (1100-vs[i][2])*1.045) for i in used]
    if config.get("basis", "drawn") != "drawn":
        for name, lo, hi, cut in [("Eye plane",245,368,151),("Smile",397,464,74),
                ("Malar contour",357,421,145),("Bridge",290,410,30),("Jaw",448,502,220)]:
            groups[name] = [i for i in used if lo <= vs[i][1] <= hi and abs(vs[i][0]) < cut and vs[i][2]<1040]
    result = coords, [[idx[i] for i in f] for f in fs], {
        key: [idx[i] for i in group] for key, group in groups.items()
    }
    if with_chart:
        return (*result, (rows, vs, used, chart))
    return result
