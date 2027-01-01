"""Export Mishty mesh in a compact interchange format bound to player_default_torso_tpp's 85 bones."""
import os, json, struct, math, bpy
from collections import defaultdict

WORK = r'D:\workplace2\DL2\work'
IN_BLEND = os.path.join(WORK, 'output', 'Mishty_DL2_Adapted.blend')
SIDECAR = os.path.join(WORK, 'dl2_assets', 'nightrunner', 'player_default_torso_tpp.mesh.json')
DL2_SKEL = os.path.join(WORK, 'dl2_assets', 'dl2_player_skeleton.json')
OUT_BIN = os.path.join(WORK, 'dl2_assets', 'mishty_dl2_interchange.bin')
MAX_TOTAL_VERTS = 60000

bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
obj = bpy.data.objects['Mishty_Body']
mesh = obj.data

sid = json.load(open(SIDECAR, encoding='utf-8'))
target_bones = [e['name'] for e in sid['entities']]
tset = set(target_bones)
skel = json.load(open(DL2_SKEL, encoding='utf-8'))
# DL2 head positions in Y-up (x left, y up, z front)
pos271 = {b['name']: b['head'] for b in skel['bones']}
#propto
idx85 = {n: i for i, n in enumerate(target_bones)}

# nearest target bone for each DL2 271-bone name
near85 = {}
for n, p in pos271.items():
    if n in idx85:
        near85[n] = idx85[n]
        continue
    best = min(target_bones, key=lambda t: math.dist(p, pos271.get(t, p)))
    near85[n] = idx85[best]

# decimate to <= MAX_TOTAL_VERTS
orig_v = len(mesh.vertices)
if orig_v > MAX_TOTAL_VERTS:
    dec = obj.modifiers.new('Decimate_DL2', 'DECIMATE')
    dec.ratio = MAX_TOTAL_VERTS / orig_v
    dec.decimate_type = 'COLLAPSE'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=dec.name)
print('verts', orig_v, '->', len(mesh.vertices), 'polys', len(mesh.polygons))

# per-vertex 4-lane weights in 85-bone entity space
vweights = [None] * len(mesh.vertices)
gnames = [g.name for g in obj.vertex_groups]
for vi, v in enumerate(mesh.vertices):
    wd = defaultdict(float)
    for g in v.groups:
        if g.weight < 1e-4 or g.group >= len(gnames): continue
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

def slot_of(mat_name):
    n = mat_name.lower()
    if any(k in n for k in ('eye', 'face', 'skin', 'body', 'mouth', 'teeth', 'tongue', 'emotion')):
        return 1  # detail
    if any(k in n for k in ('access', 'belt', 'metal', 'clasp', 'shoes', 'bag', 'charm', 'extra')):
        return 2  # zipper / accents
    if any(k in n for k in ('hair', 'glove', 'sock', 'sleeve', 'shin', 'cloth')):
        return 3  # sleeves
    return 0  # torso

submeshes = [{'verts': [], 'faces': [], 'vmap': {}} for _ in range(4)]
for poly in mesh.polygons:
    mat = mesh.materials[poly.material_index] if poly.material_index < len(mesh.materials) else None
    s = slot_of(mat.name if mat else '')
    sm = submeshes[s]
    tri = []
    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index
        if vi not in sm['vmap']:
            sm['vmap'][vi] = len(sm['verts'])
            sm['verts'].append(vi)
        tri.append(sm['vmap'][vi])
    if len(tri) >= 3:
        sm['faces'].append(tuple(tri[:3]))

total_v = sum(len(s['verts']) for s in submeshes)
print('submesh verts', [len(s['verts']) for s in submeshes], 'faces', [len(s['faces']) for s in submeshes], 'total verts', total_v)
if total_v > 65535:
    raise RuntimeError('total verts %d exceeds u16 window limit 65535' % total_v)

with open(OUT_BIN, 'wb') as f:
    f.write(struct.pack('<i', 4))
    for s in submeshes:
        nv, nf = len(s['verts']), len(s['faces'])
        f.write(struct.pack('<2i', nv, nf))
        for vi in s['verts']:
            v = mesh.vertices[vi]
            # Blender (X left, -Y front, Z up) -> DL2 (X left, Y up, Z front)
            f.write(struct.pack('<3f', v.co.x, v.co.z, -v.co.y))
        for vi in s['verts']:
            v = mesh.vertices[vi]
            n = v.normal
            f.write(struct.pack('<3f', n.x, n.z, -n.y))
        for vi in s['verts']:
            f.write(struct.pack('<2f', *uv_layer[vi].uv))
        for vi in s['verts']:
            lanes = vweights[vi]
            f.write(struct.pack('<4i', *(b for b, _ in lanes)))
        for vi in s['verts']:
            lanes = vweights[vi]
            f.write(struct.pack('<4f', *(w for _, w in lanes)))
        for tri in s['faces']:
            f.write(struct.pack('<3H', *tri))
print('WROTE', OUT_BIN, os.path.getsize(OUT_BIN))
