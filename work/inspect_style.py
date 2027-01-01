import bpy, json

out = {"materials": {}, "lights": [], "cameras": [], "world": None, "compositor": False,
       "render": {}, "collections": [], "outline_objects": []}
sc = bpy.context.scene
out["render"] = {
    "engine": sc.render.engine,
    "resolution": [sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage],
    "film_transparent": sc.render.film_transparent,
    "view_transform": sc.view_settings.view_transform,
    "look": sc.view_settings.look,
    "exposure": sc.view_settings.exposure,
    "gamma": sc.view_settings.gamma,
    "use_compositing": sc.use_nodes,
}
if sc.world and sc.world.use_nodes:
    out["world"] = [{"type": n.type, "name": n.name} for n in sc.world.node_tree.nodes]
for o in bpy.data.objects:
    if o.type == 'LIGHT':
        out["lights"].append({"name": o.name, "type": o.data.type, "energy": o.data.energy,
                              "color": list(o.data.color), "loc": list(o.location), "rot": list(o.rotation_euler)})
    elif o.type == 'CAMERA':
        out["cameras"].append({"name": o.name, "loc": list(o.location), "rot": list(o.rotation_euler),
                               "lens": o.data.lens})
    if '描边' in o.name or 'Outline' in o.name or o.name.startswith('P0_'):
        out["outline_objects"].append({"name": o.name, "type": o.type})

def dump_node(n):
    d = {"type": n.type, "name": n.name, "label": n.label}
    if n.type == 'TEX_IMAGE' and n.image:
        d["image"] = n.image.name
    if n.type == 'BSDF_PRINCIPLED':
        d["inputs"] = {k: (list(v.default_value) if hasattr(v.default_value, '__iter__') else v.default_value)
                       for k, v in n.inputs.items() if not v.is_linked and hasattr(v, 'default_value')
                       and isinstance(v.default_value, (int, float, list, tuple))}
    return d

for m in bpy.data.materials:
    info = {"use_nodes": m.use_nodes, "blend_method": getattr(m, 'blend_method', None),
            "surface_render_method": getattr(m, 'surface_render_method', None),
            "use_backface_culling": m.use_backface_culling, "nodes": [], "links": []}
    if m.use_nodes and m.node_tree:
        info["nodes"] = [dump_node(n) for n in m.node_tree.nodes]
        info["links"] = [f"{l.from_node.name}.{l.from_socket.name} -> {l.to_node.name}.{l.to_socket.name}"
                         for l in m.node_tree.links]
    out["materials"][m.name] = info

p = r'D:\workplace2\DL2\work\style_info.json'
with open(p, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("WROTE", p)
