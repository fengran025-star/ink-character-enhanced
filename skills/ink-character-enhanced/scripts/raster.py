"""Orthographic geometry passes for studio.py. Uses only NumPy and the standard library."""
import struct
import zlib

import numpy as np


def png(path,image):
    if image.ndim==2:
        depth,mode=16,0
        image=image.astype(">u2")
    else:
        depth,mode=8,2
        image=np.clip(image,0,255).astype("u1")
    h,w=image.shape[:2]
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    header=struct.pack(">IIBBBBB",w,h,depth,mode,0,0,0)
    raw=b"".join(b"\0"+row.tobytes() for row in image)
    with path.open("xb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)+chunk(b"IDAT",zlib.compress(raw,5))+chunk(b"IEND",b""))


def encode(mask):
    output=[]
    for row in mask:
        starts=np.r_[0,np.flatnonzero(row[1:]!=row[:-1])+1]
        output.append(np.stack((starts,row[starts]),axis=1).tolist())
    return output


def values(data,prop,dtype=np.int32,width=1):
    dest=np.empty(len(data)*width,dtype=dtype)
    data.foreach_get(prop,dest)
    return dest if width==1 else dest.reshape(-1,width)


def geometry(mesh,matrix,identifier,palette):
    """Keep genuine evaluated polygon boundaries, excluding hidden triangulation diagonals."""
    mesh.calc_loop_triangles()
    world=np.asarray(matrix,dtype=float)
    normal_matrix=np.linalg.inv(world[:3,:3]).T
    xyz=values(mesh.vertices,"co",np.float32,3)@world[:3,:3].T+world[:3,3]
    tri=values(mesh.loop_triangles,"vertices",width=3)
    indices=values(mesh.loop_triangles,"loops",width=3)
    poly=values(mesh.loop_triangles,"polygon_index")
    corners=values(mesh.corner_normals,"vector",np.float32,3)
    if len(corners)==len(mesh.loops):
        normal=corners[indices]@normal_matrix.T
    else:
        # Exporters may leave the per-corner domain empty. Fall back to evaluated face normals.
        raw=values(mesh.polygons,"normal",np.float32,3)[poly]@normal_matrix.T
        normal=np.repeat(raw[:,None,:],3,axis=1)
    normal/=np.maximum(np.linalg.norm(normal,axis=2,keepdims=True),1.e-15)
    lower=values(mesh.polygons,"loop_start")[poly,None]
    n=values(mesh.polygons,"loop_total")[poly,None]
    relative=indices-lower
    gap=np.abs(relative[:,[1,2,0]]-relative[:,[2,0,1]])
    edges=(gap==1)|(gap==n-1)
    slots=values(mesh.polygons,"material_index")[poly]
    mask=np.full(len(tri),identifier,dtype=np.int32)
    for key,index in palette.items():
        mask[slots==key]=index
    if not np.isfinite(xyz).all() or not np.isfinite(normal).all():
        raise ValueError("Nonfinite coordinates or normals")
    return xyz,tri,normal,edges,identifier,mask


def batches(areas,limit=200000):
    # Bound temporary arrays even when a single triangle fills the frame.
    stops=np.cumsum(areas,dtype=np.int64)
    for start in range(0,int(stops[-1]),limit):
        positions=np.arange(start,min(start+limit,stops[-1]))
        t=np.searchsorted(stops,positions,side="right")
        yield t,positions-(stops[t]-areas[t])


class Raster:
    def __init__(self,size,clip,view):
        self.w,self.h=size
        self.clip=np.asarray(clip)
        if not np.allclose(self.clip[3],[0,0,0,1]):
            raise ValueError("The geometry pass requires an orthographic camera")
        self.light=np.asarray(view)[:3,:3].T@np.array([-.34,.49,.80])
        n=self.w*self.h
        self.z=np.full(n,np.inf)
        self.obj=np.zeros(n,dtype=np.int32)
        self.mask=np.zeros(n,dtype=np.int32)
        self.shade=np.zeros(n,dtype=np.float32)
        self.ink=np.zeros(n,dtype=np.float32)

    def draw(self,part):
        xyz,tri,normals,edges,obj,mask=part
        point=xyz@self.clip[:3,:3].T+self.clip[:3,3]
        point[:,:2]=(point[:,:2]*[.5,-.5]+.5)*[self.w,self.h]
        p=point[tri]
        if not len(p):
            return
        lo=np.maximum(np.ceil(p[:,:,:2].min(axis=1)-.5),0).astype(np.int64)
        hi=np.minimum(np.floor(p[:,:,:2].max(axis=1)-.5),[self.w-1,self.h-1]).astype(np.int64)
        w,h=(hi-lo+1).T
        u,v=p[:,1,:2]-p[:,0,:2],p[:,2,:2]-p[:,0,:2]
        d=u[:,0]*v[:,1]-u[:,1]*v[:,0]
        side=np.linalg.norm(p[:,[1,2,0],:2]-p[:,[2,0,1],:2],axis=2)
        alt=np.where(edges,np.abs(d[:,None])/np.maximum(1.e-12,side),0.)
        cost=np.where((w>0)&(h>0)&(np.abs(d)>1.e-11),w*h,0)
        for j,loc in batches(cost):
            x=lo[j,0]+loc%w[j]
            y=lo[j,1]+loc//w[j]
            X=x+.5-p[j,0,0]
            Y=y+.5-p[j,0,1]
            b=(X*v[j,1]-Y*v[j,0])/d[j]
            c=(Y*u[j,0]-X*u[j,1])/d[j]
            bary=np.column_stack((1-b-c,b,c))
            good=np.min(bary,axis=1)>=-1.e-8
            if not good.any():
                continue
            j,bary=j[good],bary[good]
            ix=(y*self.w+x)[good]
            z=(bary*p[j,:,2]).sum(axis=1)
            take=(np.abs(z)<=1)&(z<self.z[ix])
            if not take.any():
                continue
            ix,z,j,bary=ix[take],z[take],j[take],bary[take]
            order=np.lexsort((z,ix))
            first=order[np.r_[True,np.diff(ix[order])!=0]]
            ix,z,j,bary=ix[first],z[first],j[first],bary[first]
            self.z[ix]=z
            self.obj[ix]=obj
            self.mask[ix]=mask[j]
            n=np.einsum("ij,ijk->ik",bary,normals[j])
            brightness=(n@self.light)/np.maximum(1.e-10,np.linalg.norm(n,axis=1))
            self.shade[ix]=np.clip(135.+99.*brightness,60.,235.)
            dist=np.where(edges[j],bary*alt[j],np.inf).min(axis=1)
            self.ink[ix]=np.clip(1.14-dist,0.,1.)

    def save(self,folder,stem):
        w,h=self.w,self.h
        if not self.obj.any():
            raise ValueError("No visible geometry in "+stem)
        mask=self.mask.reshape(h,w)
        png(folder/(stem+"-mask.png"),mask)
        bits=self.mask.astype(np.uint32)*np.uint32(2654435761)
        colors=np.column_stack([(bits>>shift)&255 for shift in (0,8,16)])
        png(folder/(stem+"-labels.png"),colors.reshape(h,w,3))
        for suffix,weight in (("clay",0.),("wire",1.)):
            s=self.shade[:,None]
            rgb=s*[.985,1.,1.015]
            line=weight*self.ink[:,None]
            rgb=rgb*(1-line)+line*[23.,41.,54.]
            rgb[self.obj==0]=[224.,230.,234.]
            png(folder/(stem+"-"+suffix+".png"),rgb.reshape(h,w,3))
        return self.obj.reshape(h,w)
