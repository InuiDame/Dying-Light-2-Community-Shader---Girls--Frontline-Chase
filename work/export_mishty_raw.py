"""Export the decimated Mishty mesh with per-face PMX material and UV for atlas baking."""
import os, json, struct, sys, math, bpy
from collections import defaultdict

sys.path.insert(0, r'D:\workplace2\DL2\work')
import pmx_parser

WORK = r'D:\workplace2\DL2\work'
IN_BLEND = os.path.join(WORK, 'output', 'Mishty_DL2_Adapted.blend')
PMX = os.path.join(WORK, 'Mishty_米什缇01皮肤', 'GirlsFrontline MishtySSR0101.pmx')
SIDECAR = os.path.join(WORK, 'dl2_assets', 'nightrunner', 'player_default_torso_tpp.mesh.json')
DL2_SKEL = os.path.join(WORK, 'dl2_assets', 'dl2_player_skeleton.json')
OUT_BIN = os.path.join(WORK, 'dl2_assets', 'mishty_raw.bin')
OUT_META = os.path.join(WORK, 'dl2_assets', 'mishty_raw_meta.json')
MAX_TOTAL_VERTS = 60000

bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
obj = bpy.data.objects['Mishty_Body']
mesh = obj.data

sid = json.load(open(SIDECAR, encoding='utf-8'))
target_bones = [e['name'] for e in sid['entities']]
skel = json.load(open(DL2_SKEL, encoding='utf-8'))
pos271 = {b['name']: b['head'] for b in skel['bones']}
idx85 = {n: i for i, n in enumerate(target_bones)}
near85 = {}
for n, p in pos271.items():
    if n in idx85:
        near85[n] = idx85[n]
        continue
    best = min(target_bones, key=lambda t: math.dist(p, pos271[t]) if t in pos271 else 1e9)
    near85[n] = idx85[best]

orig_v = len(mesh.vertices)
if orig_v > MAX_TOTAL_VERTS:
    dec = obj.modifiers.new('Decimate_DL2', 'DECIMATE')
    dec.ratio = MAX_TOTAL_VERTS / orig_v
    dec.decimate_type = 'COLLAPSE'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=dec.name)
print('verts', orig_v, '->', len(mesh.vertices), 'polys', len(mesh.polygons))

vweights = [None] * len(mesh.vertices)
gnames = [g.name for g in obj.vertex_groups]
for vi, v in enumerate(mesh.vertices):
    wd = defaultdict(float)
    for g in v.groups:
        if g.weight < 1e-4 or g.group >= len(gnames):
            continue
        tgt = near85.get(gnames[g.group])
        if tgt is not None:
            wd[tgt] += g.weight
    if not wd:
        wd[near85.get('pelvis', 0)] = 1.0
    top = sorted(wd.items(), key=lambda x: -x[1])[:4]
    tot = sum(w for _, w in top)
    lanes = [(0, 0.0)] * 4
    for k, (bi, w) in enumerate(top):
        lanes[k] = (bi, w / tot)
    vweights[vi] = lanes

uv_layer = mesh.uv_layers.active.data
mats = pmx_parser.parse(PMX)['materials']
mat_names = [m['name_en'] or m['name'] for m in mats]

# map Blender material name -> PMX material index
bl_mat_to_pmx = {}
for i, ms in enumerate(mesh.materials):
    if ms is None:
        continue
    if ms.name.startswith('Mishty_'):
        try:
            bl_mat_to_pmx[i] = int(ms.name.split('_')[1])
        except ValueError:
            pass

faces = []
for poly in mesh.polygons:
    pmx_mat = bl_mat_to_pmx.get(poly.material_index, 0)
    loop_tris = list(poly.loop_indices)
    for k in range(1, len(loop_tris) - 1):
        lis = (loop_tris[0], loop_tris[k], loop_tris[k + 1])
        faces.append((pmx_mat, [(mesh.loops[li].vertex_index, tuple(uv_layer[li].uv)) for li in lis]))
print('faces', len(faces), 'pmx mats used', len(set(f[0] for f in faces)))

with open(OUT_BIN, 'wb') as f:
    f.write(struct.pack('<2i', len(mesh.vertices), len(faces)))
    for v in mesh.vertices:
        f.write(struct.pack('<3f', v.co.x, v.co.z, -v.co.y))
        n = v.normal
        f.write(struct.pack('<3f', n.x, n.z, -n.y))
        lanes = vweights[v.index]
        f.write(struct.pack('<4i', *(b for b, _ in lanes)))
        f.write(struct.pack('<4f', *(w for _, w in lanes)))
    for pmx_mat, corners in faces:
        f.write(struct.pack('<h', pmx_mat))
        for vi, uv in corners:
            f.write(struct.pack('<i2f', vi, uv[0], uv[1]))
print('WROTE', OUT_BIN, os.path.getsize(OUT_BIN))

meta = {
    'materials': [{'name': m['name_en'] or m['name'], 'tex_idx': m['tex_idx'],
                   'diffuse': m['diffuse'], 'sphere_tex_idx': m['sphere_tex_idx']}
                  for m in mats],
    'textures': [t['path'] for t in pmx_parser.parse(PMX)['textures']],
}
with open(OUT_META, 'w', encoding='utf-8') as o:
    json.dump(meta, o, ensure_ascii=False, indent=1)
print('WROTE', OUT_META)
