"""blender --background --factory-startup --python-exit-code 1 --python author.py -- job.json out.blend"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[2]/"scripts"))
from sections import closed_head, portrait_uv
from locks import loft, fibres, lock_rows, retained, smooth_rails


def add_mesh(name, vertices, faces, group, sub, uvs=None, n=0):
    if not name or len(name.encode("utf-8")) > 62 or name in bpy.data.objects:
        raise ValueError(f"Invalid or duplicate mesh name {name!r}")
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    if data.validate():
        raise ValueError(f"Invalid face indices in {name}")
    # Reorient closed surfaces after reflecting the opposite side.
    bm = bmesh.new()
    try:
        bm.from_mesh(data)
        if any(not e.is_manifold for e in bm.edges):
            raise ValueError(f"Open or nonmanifold edge in {name}")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(data)
    finally:
        bm.free()
    data.update()
    uv = data.uv_layers.new(name="Flow") if uvs else None
    for face in data.polygons:
        face.use_smooth = True
        if uv is None:
            continue
        seam = n and any(i % n == n-1 for i in face.vertices)
        for loop in face.loop_indices:
            i = data.loops[loop].vertex_index
            u, v = uvs[i]
            if n and len(face.vertices) == n:
                u, v = .993, .025 if i < n else .975
            elif seam and i % n == 0:
                u = .99
            uv.data[loop].uv = u, v
    ob = bpy.data.objects.new(name, data)
    group.objects.link(ob)
    if sub:
        mod = ob.modifiers.new(name="Cage", type='SUBSURF')
        mod.levels = mod.render_levels = sub
    return ob


def hairmesh(file, verts, faces, guides, unit, origin, size):
    # Optional API bridge for the extension used by the original authoring pipeline.
    from bl_ext.user_default.hairmesh.core import edit, walls, scene, hairmesh_io
    from bl_ext.user_default.hairmesh.core.vec3 import V3
    def point(v, side=1):
        x, y, z = v
        return V3(side*x*unit/size, (origin-y)*unit/size, z*unit/size)
    project = edit.new_project(file.name)
    lines = []
    for pos in verts:
        p = point(pos)
        lines.append('v %.7g %.7g %.7g' % (p.x, p.y, p.z))
    lines.extend('f '+' '.join(str(i+1) for i in f) for f in faces)
    edit.set_head(project, 'Face.obj', {'ext': 'obj', 'text': '\n'.join(lines)+'\n'})
    settings = project.settings
    settings.step, settings.proxy, settings.dev = .0262, False, .18
    settings.loopOrient, settings.straighten = .68, .31
    settings.mergeTrunks, settings.tipMode = False, 'point'
    for cfg, side, rows in guides:
        prop = edit.addItem(project, 'group', None)
        prop.name, prop.expanded = cfg["name"], False
        prop.conv = {'step': cfg.get("step", settings.step)}
        settings.convChecked.append(prop.id)
        arcs = []
        for i, points in enumerate(zip(*smooth_rails(rows)), 1):
            rail = edit.makeCurve(project, prop.id)
            rail.name = prop.name+' / '+str(i).zfill(2)
            rail.round, rail.fair = .31, .061
            for pt in points:
                rail.anchors.append(edit.newAnchor(project, point(pt, side)))
            arcs.append(rail)
        made, note = walls.createSurfaces(project, arcs, True, True)
        if len(made) != len(arcs):
            raise ValueError(f"Incomplete walls on {prop.name}: {note}")
        cap = edit.addItem(project, 'cap', prop.id)
        cap.p = dict(mode='quad', start=True, end=True, size=0, segs=2, round=1)
    scene.settle(project)
    hairmesh_io.write_project(str(file), project)


def new_path(value, ext):
    target = Path(value).resolve()
    if target.suffix.lower() != ext or target.exists() or not target.parent.is_dir():
        raise ValueError(f"Choose an unused {ext} file in an existing directory")
    return target


def build(cfg, folder, target, hm_file=None, runtime=False, glb=None):
    unit = float(cfg.get("unit_mm", .565)) / 1000.
    origin = float(cfg.get("origin_y", 310))
    size = float(cfg.get("hm_size", .25))
    if min(unit, size) <= 0 or not all(map(math.isfinite, (origin, unit, size))):
        raise ValueError("Bad scale")
    def position(p, side=1):
        x, y, z = p
        return (x*side*unit, -z*unit, (origin-y)*unit)

    if not cfg.get("head") and not cfg.get("locks"):
        raise ValueError("Provide a head or one or more locks")
    if hm_file and not (cfg.get("head") and cfg.get("locks")):
        raise ValueError("HairMesh output requires a head and locks")
    if bpy.data.filepath or not bpy.app.background:
        raise RuntimeError("Use an empty background session with no input .blend")
    if hm_file:
        # Keep the enabled extension registered. Work only in this new in-memory session.
        for obj in list(bpy.context.scene.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    collection = bpy.data.collections.new("Runtime" if runtime else "Edit")
    bpy.context.scene.collection.children.link(collection)
    report = {}
    if cfg.get("head"):
        v, f, tags, chart = closed_head(cfg["head"], folder, with_chart=True)
        head = add_mesh("Head", [position(p) for p in v], f, collection, cfg["head"].get("sub", 1))
        head["anatomy"] = "face"
        if cfg["head"].get("basis", "drawn") != "drawn":
            portrait_uv(head.data, *chart)
        for name, indices in tags.items():
            head.vertex_groups.new(name=name).add(indices, 1., 'REPLACE')
        report["Head"] = {"cage_vertices": len(v), "polygons": len(f)}
    guides = []
    for lock in cfg.get("locks", []):
        name, side = lock["name"], lock.get("side", 1)
        if side not in {1, -1}:
            raise ValueError("side must be +1 or -1")
        rows = lock_rows(lock)
        guides.append((lock, side, rows))
        keep = retained(rows, lock.get("reduce", "keep"), unit) if runtime else list(range(len(rows)))
        verts, faces, uv = loft([rows[j] for j in keep])
        n = len(rows[0])
        obj = add_mesh(name, [position(p, side) for p in verts], faces, collection,
                       lock.get("sub", 2), uv, n)
        obj["columns"], obj["side"] = n, side
        obj["id"] = name
        for attr in ("style", "tint", "seed", "ink", "front", "loose", "slide", "tucked"):
            if attr in lock:
                obj[attr] = lock[attr]
        obj["source_rows"] = keep
        report[name] = {"source_rows": len(rows), "retained": keep, "columns": n}
        if lock.get("fibres"):
            vs, fs, uv = fibres(rows, name, side, lock["fibres"], lock.get("fine", False))
            strands = add_mesh(name+".Lines", [position(p, side) for p in vs], fs, collection, 0, uv)
            strands["carrier"], strands["style"] = name, "Fine"
            strands["seed"], strands["tint"] = lock.get("seed", 0.), lock.get("tint", 0.)
            strands["ink"], strands["filaments"] = 0., 1
    if hm_file:
        hairmesh(hm_file, v, f, guides, unit, origin, size)
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(target), copy=True, check_existing=True):
        raise RuntimeError("Could not write build")
    if glb:
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT')
        for item in collection.objects:
            if item.type=='MESH':
                item.select_set(True)
        status=bpy.ops.export_scene.gltf(filepath=str(glb),use_selection=True,export_format='GLB',
            export_apply=True,export_yup=True,export_materials='EXPORT',export_cameras=False,
            export_lights=False,export_animations=False,export_extras=True,export_texcoords=True)
        if 'FINISHED' not in status:
            raise RuntimeError("Cannot export the evaluated portrait mesh")
    print(json.dumps(report, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("job", type=Path)
    ap.add_argument("output")
    ap.add_argument("--glb")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--hairmesh")
    mode.add_argument("--runtime-copy", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    spec = json.loads(args.job.read_text(encoding="utf-8-sig"))
    build(spec, args.job.resolve().parent, new_path(args.output, ".blend"),
          new_path(args.hairmesh, ".hairmesh") if args.hairmesh else None, args.runtime_copy,
          new_path(args.glb, ".glb") if args.glb else None)


if __name__ == "__main__":
    main()
