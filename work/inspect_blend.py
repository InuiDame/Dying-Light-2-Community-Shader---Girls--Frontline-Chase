import bpy, json, sys

info = {
    "file": bpy.data.filepath,
    "version": bpy.app.version_string,
    "scenes": [],
    "objects": [],
    "armatures": [],
    "materials": [m.name for m in bpy.data.materials],
    "images": [],
    "collections": [c.name for c in bpy.data.collections],
}
for sc in bpy.data.scenes:
    info["scenes"].append({
        "name": sc.name,
        "render_engine": sc.render.engine,
        "resolution": [sc.render.resolution_x, sc.render.resolution_y],
    })
for o in bpy.data.objects:
    rec = {"name": o.name, "type": o.type, "parent": o.parent.name if o.parent else None}
    if o.type == "MESH":
        rec["verts"] = len(o.data.vertices)
        rec["polys"] = len(o.data.polygons)
        rec["materials"] = [m.name if m else None for m in o.data.materials]
        rec["vgroups"] = [g.name for g in o.vertex_groups][:60]
        rec["vgroup_count"] = len(o.vertex_groups)
    elif o.type == "ARMATURE":
        rec["bones"] = [b.name for b in o.data.bones]
        rec["bone_count"] = len(o.data.bones)
        info["armatures"].append(rec["name"])
    info["objects"].append(rec)
for im in bpy.data.images:
    info["images"].append({"name": im.name, "filepath": im.filepath, "size": list(im.size), "packed": bool(im.packed_file)})

out = r"D:\workplace2\DL2\work\blend_info.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(info, f, ensure_ascii=False, indent=1)
print("WROTE", out, "objects", len(info["objects"]), "materials", len(info["materials"]), "images", len(info["images"]))
