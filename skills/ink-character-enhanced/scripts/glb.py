"""Read a GLB 2 container offline. Summarize stored primitives, not rendered frames."""
import argparse
import json
from pathlib import Path
from struct import unpack
from guide import hashed


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def integer(value, label, lo=0):
    need(type(value) is int and value>=lo,label)
    return value


def directory(path):
    length=path.stat().st_size
    need(20<=length<2**32,"GLB size outside the container range")
    doc=None
    binary=None
    other=0
    with path.open("rb") as file:
        magic,v,n=unpack("<4sII",file.read(12))
        need((magic,v,n)==(b"glTF",2,length),"Bad header or incomplete file")
        index=0
        while file.tell()<length:
            need(length-file.tell()>=8,"Incomplete chunk header")
            count,kind=unpack("<I4s",file.read(8))
            need(count%4==0 and file.tell()+count<=length,"Chunk length or alignment")
            if kind==b"JSON":
                need(index==0 and 0<count<=64*1024*1024,"Check the first JSON chunk or use a larger-file validator")
                doc=json.loads(file.read(count).decode("utf-8"))
            else:
                if kind==b"BIN\0":
                    need(index==1 and binary is None,"Expected one BIN chunk after JSON")
                    binary=count
                else:
                    other+=1
                file.seek(count,1)
            index+=1
    need(doc and doc.get("asset",{}).get("version")=="2.0","Expected a glTF 2.0 asset")
    return doc,binary,other


def inspect(path):
    data,binary,other=directory(path)
    warnings=[]
    def lookup(name,idx):
        rows=data.get(name,[])
        need(type(idx) is int and 0<=idx<len(rows),"Invalid "+name+" index")
        return rows[idx]
    external=[]
    for group in ("buffers","images"):
        for i,row in enumerate(data.get(group,[])):
            if "uri" in row:
                if not row["uri"].lower().startswith("data:"):
                    external.append([group,i])
            elif group=="images":
                lookup("bufferViews",row["bufferView"])
                need(bool(row.get("mimeType")),"Image requires a MIME type")
            else:
                size=integer(row["byteLength"],"Invalid buffer size",1)
                need(i==0 and binary is not None and size<=binary<=size+3,"Check embedded buffer length")
    if external:
        warnings.append("External file dependencies. Pack them before delivery.")
    if other:
        warnings.append("Unknown chunk types skipped")
    for view in data.get("bufferViews",[]):
        buf=lookup("buffers",view["buffer"])
        end=integer(view.get("byteOffset",0),"Invalid byte offset")+integer(view["byteLength"],"Invalid view length",1)
        need(end<=integer(buf["byteLength"],"Invalid buffer length",1),"View extends past buffer")
    widths={5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}
    dimensions={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
    for idx,a in enumerate(data.get("accessors",[])):
        n=integer(a["count"],"Invalid count",1)
        if "sparse" in a:
            warnings.append("Sparse payload not decoded at accessor "+str(idx))
        if "bufferView" not in a:
            continue
        view=lookup("bufferViews",a["bufferView"])
        unit=widths.get(a["componentType"])
        need(unit is not None,"Unknown component size")
        if a["type"] not in dimensions:
            need(a["type"] in ("MAT2","MAT3","MAT4"),"Unknown accessor type")
            continue  # Matrix column alignment is left to the full validator.
        size=unit*dimensions[a["type"]]
        stride=integer(view.get("byteStride",size),"Invalid stride",size)
        end=integer(a.get("byteOffset",0),"Invalid accessor offset")+(n-1)*stride+size
        need(end<=view["byteLength"],"Accessor extends past view: "+str(idx))
    rows=[]
    for i,mesh in enumerate(data.get("meshes",[])):
        for j,p in enumerate(mesh["primitives"]):
            attrs=p["attributes"]
            pos=lookup("accessors",attrs["POSITION"])
            need(pos["type"]=="VEC3","Expected XYZ positions")
            for attribute in attrs.values():
                need(lookup("accessors",attribute)["count"]==pos["count"],"Mismatched attribute count")
            if "indices" in p:
                acc=lookup("accessors",p["indices"])
                need(acc["type"]=="SCALAR" and acc["componentType"] in (5121,5123,5125),"Invalid index format")
                n=acc["count"]
            else:
                n=pos["count"]
            mode=p.get("mode",4)
            need(type(mode) is int and 0<=mode<=6,"Unknown primitive mode")
            if mode==4:
                need(n%3==0,"Incomplete triangles")
            triangles=n//3 if mode==4 else max(n-2,0) if mode in (5,6) else 0
            for target in p.get("targets",[]):
                for accessor in target.values():
                    need(lookup("accessors",accessor)["count"]==pos["count"],"Morph target size mismatch")
            if "material" in p:
                mat=lookup("materials",p["material"])
                info=mat.get("pbrMetallicRoughness",{}).get("baseColorTexture")
                if info is not None:
                    lookup("textures",info["index"])
                    uv=info.get("extensions",{}).get("KHR_texture_transform",{}).get("texCoord",info.get("texCoord",0))
                    if "TEXCOORD_"+str(uv) not in attrs:
                        warnings.append(f"Missing color UV at primitive {i}/{j}")
            if mode>=4 and "NORMAL" not in attrs:
                warnings.append(f"Check missing normals at primitive {i}/{j}")
            rows.append({"mesh":i,"primitive":j,"mode":mode,"vertices":pos["count"],
                         "triangles":triangles,"morphs":len(p.get("targets",[])),
                         "attributes":sorted(attrs)})
    if not rows:
        warnings.append("No stored mesh primitives")
    return {"schema":"ink-glb-1","sha256":hashed(path),"size":path.stat().st_size,
            "triangles":sum(r["triangles"]for r in rows),"primitives":rows,"external":external,
            "counts":{k:len(data.get(k,[]))for k in ("meshes","scenes","nodes","materials","textures","images","animations")},
            "required_extensions":data.get("extensionsRequired",[]),"warnings":warnings}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("report",type=Path)
    args=parser.parse_args()
    data=inspect(args.model)
    with args.report.open("x",encoding="utf-8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
        f.write("\n")
    print("Stored triangles",data["triangles"],"Warnings",len(data["warnings"]))
