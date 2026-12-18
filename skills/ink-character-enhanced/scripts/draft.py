"""Prepare editable static parts from a design and optional approved reference landmarks.
No image generation, model download, rig or claim of a measured depth.
"""
import argparse
import json
import math
from pathlib import Path

from guide import hashed, local, read, reference_ok

# A neutral drawing scaffold in head-height units. All defaults are hypotheses.
DEFAULT={
    "heads":6.8,"width":.77,"depth":.83,"jaw":.88,"shoulders":2.1,
    "eye_level":.402,"eye_spacing":.404,"eye_width":.23,"opening":.105,
    "mouth_level":.168,"mouth_width":.21,"hair_length":.86,"part":-.18,
    "shoulder_drop":.23,"waist_height":.565,
}
RANGES={
    "heads":(3.7,9.5),"width":(.55,1.2),"depth":(.55,1.32),"jaw":(.68,1.04),
    "shoulders":(1.12,3.3),"eye_level":(.31,.6),"eye_spacing":(.29,.54),
    "eye_width":(.115,.32),"opening":(.043,.168),"mouth_level":(.1,.24),
    "mouth_width":(.1,.38),"hair_length":(.38,2.75),"part":(-.68,.68),
    "shoulder_drop":(.10,.42),"waist_height":(.47,.65)
}
PALETTE={"face":"#F2CBAC","hair":"#243445","edge":"#1B2332","white":"#FFFBF4",
         "iris":"#5D8075","lip":"#90524F","ear":"#E5AC95","shirt":"#EEEFE8",
         "accent":"#317B7C","uniform":"#354260"}


def derive(spec,root):
    evidence={}
    source=spec.get("landmarks")
    if source:
        job=read(local(root,source["job"]))
        row,=[v for v in job["views"] if v["id"]==source["view"]]
        if not row.get("reference") or not row.get("reference_size") or not row.get("sha256",{}).get("reference"):
            raise ValueError("Bind the original image, dimensions and digest first")
        if not reference_ok(row,[]) or row.get("mirror") or row.get("clipped"):
            raise ValueError("Choose an approved upright reference in its display orientation")
        image=local(root,row["reference"])
        ref_hash=hashed(image)
        if ref_hash!=row["sha256"]["reference"]:
            raise ValueError("Reconfirm the reference image bytes")
        w,h=row["reference_size"]
        points={name:m["ref"] for name,m in row["marks"].items()
                if m.get("ref") is not None and m.get("confidence",1)>0}
        if any(type(n) is not int or n<=0 for n in (w,h)):
            raise ValueError("Check the reference dimensions")
        if any(len(p)!=2 or not all(type(n) in (int,float) and math.isfinite(n) for n in p)
               or not 0<=p[0]<w or not 0<=p[1]<h for p in points.values()):
            raise ValueError("Points outside the reference")
        def observed(key,names,value):
            evidence[key]={"pixels":{n:points[n] for n in names},"value":value,"source":source["view"],"labels":names,"sha256":ref_hash}
        def span(a,b):
            return abs(points[a][0]-points[b][0])
        if {"crown","chin"}<=points.keys():
            z=points["chin"][1]
            head=z-points["crown"][1]
            if head<12:
                raise ValueError("Check crown and chin positions in pixels")
            if {"lid_top","lid_bottom"}<=points.keys():
                observed("opening",["lid_top","lid_bottom","crown","chin"],
                         (points["lid_bottom"][1]-points["lid_top"][1])/head)
            if "floor" in points:
                full=points["floor"][1]-points["crown"][1]
                observed("heads",["crown","chin","floor"],full/head)
                if "waist" in points and full>0:
                    observed("waist_height",["waist","crown","floor"],(points["floor"][1]-points["waist"][1])/full)
            if {"headL","headR"}<=points.keys():
                observed("width",["headL","headR","crown","chin"],span("headL","headR")/head)
            if {"shoulderL","shoulderR"}<=points.keys():
                y=(points["shoulderL"][1]+points["shoulderR"][1])*.5
                observed("shoulder_drop",["shoulderL","shoulderR","crown","chin"],(y-z)/head)
            for key,a,b in (("eye_level","eye_L","eye_R"),("mouth_level","lip_L","lip_R")):
                if {a,b}<=points.keys():
                    observed(key,["chin","crown",a,b],(z-.5*(points[a][1]+points[b][1]))/head)
        if {"headL","headR"}<=points.keys():
            width=span("headL","headR")
            if width<12:
                raise ValueError("Check anatomical width markers")
            for key,a,b in (("eye_spacing","eye_L","eye_R"),("mouth_width","lip_L","lip_R"),
                            ("shoulders","shoulderL","shoulderR"),("eye_width","inner","outer")):
                if {a,b}<=points.keys():
                    observed(key,["headL","headR",a,b],span(a,b)/width)
        if not evidence:
            raise ValueError("No supported measurement pair. Use crown/chin with a feature or add headL/headR.")
    choice=spec.get("design",{})
    if set(choice)-set(DEFAULT):
        raise ValueError("Unknown design parameter")
    params={**DEFAULT,**{k:e["value"]for k,e in evidence.items()},**choice}
    for key,value in params.items():
        low,high=RANGES[key]
        if type(value) not in (float,int) or not low<=value<=high:
            raise ValueError(f"{key}: outside this scaffold ({low} to {high}). Check landmarks or author custom sections.")
    if params["eye_spacing"]-params["eye_width"]*1.32<.045 or params["eye_spacing"]+params["eye_width"]*1.32>.92:
        raise ValueError("Eye margins overlap the bridge or the outside of the face")
    if params["eye_level"]-params["opening"]*.86<=params["mouth_level"]+.085:
        raise ValueError("Insufficient room for separate eye and lip patches")
    if params["heads"]*(1-params["waist_height"])<=1+params["shoulder_drop"]+.22:
        raise ValueError("Waist and shoulder stations overlap")
    return params,dict(measurements=evidence,design=choice,
                       assumed={k:v for k,v in params.items() if k not in evidence and k not in choice},
                       overrides=sorted(set(evidence)&set(choice)))


def interp(x,knots):
    for (a,v),(b,w) in zip(knots,knots[1:]):
        if x<=b:
            return v+(w-v)*max(0,(x-a)/(b-a))
    return knots[-1][1]


def mix(a,b,t):
    return [i+t*(j-i) for i,j in zip(a,b)]


class Net:
    def __init__(self):
        self.points=[]
        self.faces=[]
        self.groups={}
        self.shades=[]

    def point(self,p):
        self.points.append(p)
        return len(self.points)-1

    def poly(self,ids,shade):
        if len(set(ids))!=len(ids) or len(ids)<3:
            raise ValueError("Invalid control polygon")
        self.faces.append(list(ids))
        self.shades.append(shade)

    def bridge(self,left,right,mat):
        if len(left)!=len(right):
            raise ValueError("Loop mismatch")
        for j in range(len(left)):
            self.poly((left[j-1],left[j],right[j],right[j-1]),mat)

    def part(self,name,closed=True):
        return {"id":name,"net":{"points":self.points,"faces":self.faces,
                "zones":self.groups,"shades":self.shades,"closed":closed}}


def head(v):
    """One shared mesh. Excise grid patches, bridge support rings, then fill each core with quads."""
    g=Net()
    e,m,o=v["eye_level"],v["mouth_level"],v["opening"]
    w,d,base=v["width"],v["depth"],v["heads"]-1
    side=v["eye_spacing"]
    a=v["eye_width"]
    gap=e-o*.86-(m+.055)
    levels=[0.,.03,.064,m-.055,m-.032,m,m+.032,m+.055,m+.055+gap*.50,
            e-o*.86,e-o*.62,e-o*.32,e,e+o*.32,e+o*.62,e+o*.86]
    if levels[3]<=levels[2]:
        levels[2]=(levels[1]+levels[3])/2
    upper=levels[-1]
    levels.extend(upper+(1.-upper)*i/10 for i in range(1,11))
    # Around the facial meridian j=0. The common side walls are also the ear roots.
    def breadth(z):
        return interp(z,[(0,.12),(.056,.5*v["jaw"]),(.14,.77*v["jaw"]),(.29,.93),
                         (.46,.99),(.62,1),(.77,.925),(.88,.77),(.955,.49),(1,.055)])
    def front_angle(u,z,r):
        # x = (w * breadth(z)/2 + r) * sin(angle). Invert once in the frontal plane.
        sine=u/(breadth(z)+2*r/w)
        if abs(sine)>=.965:
            raise ValueError("Facial feature outside cheek support. Review width, height and jaw together.")
        return math.asin(sine)
    def phi(j,z):
        z_eye=min(max(z,levels[9]),levels[15])
        lo=front_angle(side-1.32*a,z_eye,0)
        hi=front_angle(side+1.32*a,z_eye,0)
        natural=interp(abs(j),[(0,0),(2,lo),(7,front_angle(side,z_eye,0)),(12,hi),(17,1.32),
                                (20,math.pi/2),(23,1.84),(40,math.pi)])
        lip_half=front_angle(1.35*v["mouth_width"],min(max(z,levels[3]),levels[7]),0)
        lower=interp(abs(j),[(0,0),(5,lip_half),(17,1.32),(20,math.pi/2),(23,1.84),(40,math.pi)])
        blend=min(1.,max(0.,(z-m-.055)/gap))
        return math.copysign(lower*(1-blend)+natural*blend,j)
    def surface(angle,z,relief=0.):
        side_width=breadth(z)
        back=interp(z,[(0,.15),(.10,.57),(.3,.91),(.53,1),(.75,.94),(.9,.7),(.97,.34),(1,.065)])
        x=w*side_width*math.sin(angle)/2
        nasal=(.031*math.exp(-((z-(e+m)*.5)/.048)**2)+.013*math.exp(-((z-e)/.118)**2))*math.exp(-(angle/.136)**2)
        shift=d*(.075-.315*math.exp(-(z/.165)**2))
        return [x+math.sin(angle)*relief,shift-(d*back*.5+relief)*math.cos(angle)-nasal,base+z]
    openings=[(-5,5,3,7,"Mouth",0)]
    for sign,label in ((-1,"R"),(1,"L")):
        openings.append((7*sign-5,7*sign+5,9,15,"Eye."+label,sign))
        openings.append((20*sign-3,20*sign+3,8,16,"Ear."+label,sign))
    index={}
    def vertex(i,j):
        j=(j+40)%80-40
        if (i,j) not in index:
            z=levels[i]
            index[i,j]=g.point(surface(phi(j,z),z))
        return index[i,j]
    for i in range(len(levels)-1):
        for j in range(-40,40):
            if any(x<=j<X and y<=i<Y for x,X,y,Y,_,_ in openings):
                continue
            g.poly([vertex(i,j),vertex(i,j+1),vertex(i+1,j+1),vertex(i+1,j)],"face")
    for i in (0,len(levels)-1):
        edge=[vertex(i,j) for j in range(-40,40)]
        g.poly(edge if i else edge[::-1],"face")
    for x,X,y,Y,key,s in openings:
        boundary=([(j,y) for j in range(x,X)]+[(X,i) for i in range(y,Y)]
                 +[(j,Y) for j in range(X,x,-1)]+[(x,i) for i in range(Y,y,-1)])
        edge=[vertex(i,j) for j,i in boundary]
        g.groups[key+".Base"]=edge
        if key.startswith("Eye"):
            centre=e
            width=a
            half=o/2
            rings=[("Orbit",1.18,1.28,-.007,"face"),("Lid",1.05,1.075,-.012,"face"),
                   ("Opening",1.,1.,-.011,"edge"),("Iris",.415,.86,.002,"white"),
                   ("IrisRim",.374,.79,.003,"edge"),("Pupil",.17,.425,.005,"iris")]
            core="edge"
        elif key.startswith("Ear"):
            centre=(levels[y]+levels[Y])/2
            half=(levels[Y]-levels[y])*.43
            width=.19
            rings=[("Root",1.,1.,.009,"face"),("Rim",.91,.93,.056,"face"),
                   ("Fold",.75,.78,.06,"face"),("Bowl",.57,.66,.018,"ear")]
            core="ear"
        else:
            centre=m
            half=.023
            width=v["mouth_width"]
            rings=[("Outer",1.19,1.55,.003,"face"),("Lip",1.04,.68,.008,"face"),
                   ("Seam",1.,.22,.003,"face")]
            core="lip"
        def mapped(j,i,ring):
            _,rx,ry,r,_=ring
            u=2*(j-x)/(X-x)-1
            q=2*(i-y)/(Y-y)-1
            left=u*math.sqrt(1-q*q/2)
            high=q*math.sqrt(1-u*u/2)
            z=centre+half*ry*high
            if key.startswith("Ear"):
                angle=s*math.pi/2+left*width*rx
            else:
                if key=="Mouth":
                    z+=.008*(left**2-1)
                angle=front_angle(s*side+left*width*rx,z,r)
            return surface(angle,z,r)
        for ring in rings:
            ids=[g.point(mapped(j,i,ring)) for j,i in boundary]
            g.bridge(edge,ids,ring[-1])
            g.groups[key+"."+ring[0]]=ids
            edge=ids
        grid=dict(zip(boundary,edge))
        for i in range(y+1,Y):
            for j in range(x+1,X):
                grid[j,i]=g.point(mapped(j,i,rings[-1]))
        for i in range(y,Y):
            for j in range(x,X):
                g.poly((grid[j,i],grid[j+1,i],grid[j+1,i+1],grid[j,i+1]),core)
        g.groups[key+".Centre"]=list(grid.values())
    return g.part("Face"),surface,front_angle



def assemble(v,palette):
    face,surface,front_angle=head(v)
    parts=[face]
    h=v["heads"]
    w=v["width"]
    e=v["eye_level"]
    base=h-1
    radius=math.tau
    def sweep(name,path,radii,initial,color,sides=12,power=2.):
        parts.append(dict(id=name,path=path,radii=radii,initial=initial,color=palette[color],
                          sides=sides,power=power))
    def stack(name,color,rows,count=32):
        rings=[]
        for z,x,y,rx,ry in rows:
            rings.append([[x+rx*math.sin(i*radius/count),y-ry*math.cos(i*radius/count),z] for i in range(count)])
        parts.append(dict(id=name,rings=rings,color=palette[color]))
    for s,side in ((-1,"R"),(1,"L")):
        eye=v["eye_spacing"]*s
        for kind in ("Brow","Lash"):
            path=[]
            diameters=[]
            for i in range(17):
                u=i/8-1
                if kind=="Brow":
                    z=e+.72*v["opening"]+.03+.022*(1-u*u)+.006*u*s
                    phi=front_angle(eye+v["eye_width"]*.94*u,z,.007)
                    p=surface(phi,z,.007)
                    width=.002+.0063*(1-u*u)
                else:
                    z=e+.5*v["opening"]*math.sqrt(max(0.,1-u*u))
                    p=surface(front_angle(eye+v["eye_width"]*u,z,-.005),z,-.005)
                    width=.002+.005*(1-u*u)
                path.append(p)
                diameters.append([width,width*.72])
            sweep(kind+"."+side,path,diameters,[0,0,1],"edge",8)
        angle=front_angle(eye-.078*v["eye_width"],e+v["opening"]*.16,.010)
        iris_v=e+v["opening"]*.16
        sweep("Glint."+side,[surface(angle,iris_v+t,.010) for t in (-.011,0.,.011)],
              [[.003,.002],[.01,.005],[.003,.002]],[1,0,0],"white",10)

    # Continuous cap. Hair groups grow at the visible rim and continue below the ear if requested.
    cap=Net()
    last=None
    for j in range(15):
        row=[]
        for i in range(64):
            a=radius*i/64
            low=.605+.193*math.cos(a)-.055*math.exp(-((math.sin(a)-v["part"])/.26)**2)
            z=low+(.996-low)*(j/14)
            p=surface(a,z,.039+.023*math.sin(math.pi*j/14))
            p[2]+=.018+.046*(j/14)**2
            row.append(cap.point(p))
        if last is not None:
            cap.bridge(last,row,"hair")
        last=row
    cap.poly(last,"hair")
    cap.groups["Crown"]=last
    parts.append(cap.part("HairCap",False))
    length=v["hair_length"]
    for side,tag in ((-1,"R"),(1,"L")):
        for j,a in enumerate((1.025,1.38,1.81,2.25,2.68,3.025)):
            angle=side*a
            line=[]
            widths=[]
            z0=.84-.04*j
            fall=length*(.83+.18*math.sin(j*2.3+.3)+.065*j)
            for k in range(13):
                u=k/12
                z=z0-(z0-.5+fall)*u
                arc=angle+(.13*v["part"]-.12*side)*(1-u)**2
                # Keep the volume outside the jaw before hanging freely below it.
                level=max(.32,z)
                p=surface(arc,level,.037+(.053 if j in (1,2) else .008)*math.sin(math.pi*u))
                p[2]=base+z+.026*(1-u)
                if z<.32:
                    t=min(1.,(.32-z)/.71)
                    p[1]+=(-.26 if j==0 else .25)*t*t*(3-2*t)
                    p[0]+=side*w*(.06 if j<2 else .027)*t
                line.append(p)
                taper=.085+.915*(1-u**4)
                widths.append([w*(.115 if j==0 else .137)*taper,.054*taper])
            sweep(f"Hair.{tag}.{j+1}",line,widths,[math.cos(angle),math.sin(angle),0],"hair",12)
    # Uniform volumes and simple effectors. Each joint remains a separately selectable station.
    arm=w*v["shoulders"]*.5
    top=base-v["shoulder_drop"]
    waist=h*v["waist_height"]
    reach=top-waist
    arm_r=min(arm*.223,.157*h/6.8)
    neck_r=.145*w
    depth=max(w*.24,arm*.325)
    stack("Neck","face",[(base+.21,0,.05,neck_r*1.05,neck_r),
           (base-.04,0,.035,neck_r,neck_r),(top-.04,0,.025,neck_r*1.22,neck_r*1.16)])
    stack("Jacket","shirt",[(top+.063,0,.016,neck_r*1.13,neck_r),
          (top+.023,0,0,arm*.59,depth*.76),(top-.03,0,0,arm*.9,depth*.93),
          (top-.24*reach,0,0,arm*.83,depth),(top-.64*reach,0,0,arm*.71,depth*.91),
          (waist,0,0,arm*.69,depth*.94),(waist-.10,0,0,arm*.75,depth)])
    stack("Collar","uniform",[(top+.09,0,.012,neck_r*1.22,neck_r*1.18),
          (top+.054,0,.008,neck_r*1.28,neck_r*1.25),(top+.008,0,0,arm*.68,depth*.83)])
    sweep("Tie",[[0,-depth*.89,top+.01],[0,-depth*1.048,top-.14*reach],
          [0,-depth*1.073,top-.32*reach],[0,-depth*1.055,top-.62*reach],
          [0,-depth,top-.72*reach]],[[.049,.029],[.064,.026],[.043,.02],[.073,.02],[.012,.012]],
          [1,0,0],"accent",10,2.8)
    hip=waist-h*.09
    leg_r=arm*.355
    stack("Waist","uniform",[(waist+.06,0,0,arm*.66,.95*depth),(waist-.1,0,0,arm*.714,.96*depth),
          (hip+.04,0,0,arm*.735,1.04*depth),(hip-.09,0,0,arm*.68,depth*.95)])
    for s,tag in ((-1,"R"),(1,"L")):
        elbow=top-.154*h
        wrist=top-.284*h
        x=arm*.91
        sweep("Sleeve."+tag,[[s*x*.86,0,top-.012],[s*x*.99,-.004,top-.062],
              [s*x*1.08,0,top-.068*h],[s*x*1.18,.025,elbow],[s*x*1.21,.01,elbow-.025*h],
              [s*x*1.25,-.04,wrist+.04],[s*x*1.25,-.04,wrist]],
              [[r*arm_r,r*arm_r] for r in (.66,.96,1.1,.96,.93,.72,.74)],[1,0,0],"shirt",16)
        sweep("Cuff."+tag,[[s*x*1.25,-.04,wrist+.055],[s*x*1.25,-.04,wrist-.006]],
              [[arm_r*.773,arm_r*.765]]*2,[1,0,0],"uniform")
        sweep("Hand."+tag,[[s*x*1.25,-.04,wrist+.018],[s*x*1.25,-.06,wrist-.019*h],
              [s*x*1.235,-.065,wrist-.039*h],[s*x*1.22,-.057,wrist-.056*h]],
              [[arm_r*r,arm_r*t] for r,t in ((.44,.57),(.48,.78),(.4,.71),(.22,.35))],[1,0,0],"face")
        stack("Trouser."+tag,"uniform",[(hip+.082,s*arm*.34,0,arm*.327,depth*.94),
              (hip-.11,s*arm*.36,0,leg_r,depth*.97),(hip*.63,s*arm*.38,-.03,leg_r*.85,depth*.83),
              (hip*.49,s*arm*.4,-.025,leg_r*.76,depth*.7),(hip*.42,s*arm*.41,0,leg_r*.82,depth*.72),
              (.16,s*arm*.45,0,leg_r*.74,depth*.63),(0.,s*arm*.45,-.022,leg_r*.75,depth*.77)],20)
    return parts


def measure_controls(parts,v):
    """Read generated control vertices, independent of camera, materials and modifiers."""
    named={p["id"]:p for p in parts}
    net=named["Face"]["net"]
    w=v["width"]
    def bounds(coords,axis):
        values=[p[axis] for p in coords]
        return min(values),max(values)
    def span(pair):
        return pair[1]-pair[0]
    def middle(pair):
        return sum(pair)*.5
    def zone(label,axis):
        return bounds([net["points"][i] for i in net["zones"][label]],axis)
    ears={i for k,indices in net["zones"].items() if k.startswith("Ear.") and not k.endswith(".Base") for i in indices}
    skull=[p for i,p in enumerate(net["points"]) if i not in ears]
    chin,top=bounds(skull,2)
    height=top-chin
    eyes=[zone("Eye."+side+".Opening",0) for side in ("R","L")]
    waist=named["Jacket"]["rings"][-2][0][2]
    sleeve=[named["Sleeve."+s]["path"][0] for s in ("R","L")]
    actual={"heads":top/height,"width":span(bounds(skull,0))/height,
            "eye_spacing":(middle(eyes[1])-middle(eyes[0]))/w,
            "eye_width":span(eyes[0])/w,
            "eye_level":(middle(zone("Eye.R.Opening",2))-chin)/height,
            "opening":span(zone("Eye.R.Opening",2))/height,
            "mouth_width":span(zone("Mouth.Seam",0))/w,
            "waist_height":waist/top}
    # Use the two lateral extremes for lip corners, not the curved upper edge.
    lip=[net["points"][i] for i in net["zones"]["Mouth.Seam"]]
    actual["mouth_level"]=(sum(p[2] for p in sorted(lip,key=lambda p:-abs(p[0]))[:2])/2-chin)/height
    return {"basis":"Front axes, prior to projection. Width ratios use design width. Excludes hair and ears.",
            "values":actual,"minus_design":{k:x-v[k] for k,x in actual.items()},
            "shoulder_guides":{"span":w*v["shoulders"],"z":chin-v["shoulder_drop"]},
            "sleeve_start_centres":sleeve,"units":"head heights except dimensionless ratios"}


def main(args):
    if args.init:
        if args.destination:
            raise ValueError("Use draft --init work/design.json")
        data={"height_mm":None,"design":{},"palette":{},"landmarks":None}
        with args.config.open("x",encoding="utf8") as out:
            json.dump(data,out,indent=2)
        return
    if not args.destination:
        raise ValueError("Give a new destination folder")
    spec=read(args.config)
    if "views" in spec:
        ids=[v["id"] for v in spec["views"]]
        selected=args.view or (ids[0] if len(ids)==1 else None)
        if not selected or selected not in ids:
            raise ValueError("Choose one approved, upright front view with --view ID")
        spec={"landmarks":{"job":args.config.name,"view":selected}}
    elif args.view:
        raise ValueError("--view applies to a measurement or annotation file")
    if set(spec)-{"height_mm","design","palette","landmarks"}:
        raise ValueError("Use height_mm, design, palette, landmarks")
    if set(spec.get("palette",{}))-set(PALETTE):
        raise ValueError("Check palette slot names")
    v,note=derive(spec,args.config.resolve().parent)
    hue={**PALETTE,**spec.get("palette",{})}
    mm=spec.get("height_mm")
    if mm is not None and (type(mm) not in (int,float) or not math.isfinite(mm) or mm<=0):
        raise ValueError("height_mm must be a positive physical measurement or null")
    output=dict(unit_mm=mm/v["heads"] if mm else None,palette=hue,parts=assemble(v,hue))
    note["control_measurements"]=measure_controls(output["parts"],v)
    note.update(config_sha256=hashed(args.config),parameters=v,stage="static draft",
                unverified=["Depth, clothing fit, material response and hidden shapes",
                            "Hand articulation, eyelid closure and facial deformation",
                            "Hair overlap and rigging in motion"])
    args.destination.mkdir(parents=True,exist_ok=False)
    for name,data in (("forms",output),("assumptions",note)):
        with (args.destination/(name+".json")).open("x",encoding="utf-8") as f:
            json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)
            f.write("\n")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("config",type=Path)
    cli.add_argument("destination",nargs="?",type=Path)
    cli.add_argument("--view",help="Choose a front view from a measurement file")
    cli.add_argument("--init",action="store_true")
    main(cli.parse_args())
