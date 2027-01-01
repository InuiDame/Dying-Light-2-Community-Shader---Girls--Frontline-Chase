"""Extract Mishty left/right forearm+hand from the final DL2 interchange into
FPP-ready interchange files (bone indices remapped to the 81-entity FPP arm rig).

UV0 stays identical to the Mishty atlas UV, so patching player_hands_fpp_a_dif/nrm
with the Mishty atlas makes the first-person hands show Mishty's skin/cuffs.
"""
import os, struct, json
from collections import Counter

WORK = r'D:\workplace2\DL2\work'
DL2 = os.path.join(WORK, 'dl2_assets')
NR = os.path.join(DL2, 'nightrunner')
INTER = os.path.join(DL2, 'mishty_dl2_interchange.bin')

tpp_names = [e['name'] for e in json.load(open(os.path.join(NR, 'player_default_torso_tpp.mesh.json'), encoding='utf-8'))['entities']]
fpp_names = [e['name'] for e in json.load(open(os.path.join(NR, 'player_forearm_left_long_fpp.mesh.json'), encoding='utf-8'))['entities']]
fpp_idx = {n: i for i, n in enumerate(fpp_names)}
# fallback for any TPP-only bone
fallback = {'player_collar_bn_neck1': 'neck1', 'player_collar_bn_l': 'l_clavicle',
            'player_collar_bn_r': 'r_clavicle', 'player_collar_bn_fn': 'spine3',
            'player_default_torso_tpp': 'pelvis'}
bone_map = [fpp_idx.get(n, fpp_idx.get(fallback.get(n, 'pelvis'), 0)) for n in tpp_names]

with open(INTER, 'rb') as f:
    nsub = struct.unpack('<i', f.read(4))[0]
    subs = []
    for s in range(nsub):
        nv, nf = struct.unpack('<2i', f.read(8))
        pos = struct.unpack('<%df' % (nv * 3), f.read(nv * 12))
        nrm = struct.unpack('<%df' % (nv * 3), f.read(nv * 12))
        uv0 = struct.unpack('<%df' % (nv * 2), f.read(nv * 8))
        bon = struct.unpack('<%di' % (nv * 4), f.read(nv * 4 * 4))
        wgt = struct.unpack('<%df' % (nv * 4), f.read(nv * 4 * 4))
        fac = struct.unpack('<%dH' % (nf * 3), f.read(nf * 6))
        subs.append((pos, nrm, uv0, bon, wgt, fac))

pos, nrm, uv0, bon, wgt, fac = subs[0]
nv = len(pos) // 3
nf = len(fac) // 3

ARM = {'l_forearm', 'l_foretwist', 'l_foretwist1',
       'r_forearm', 'r_foretwist', 'r_foretwist1'}
# FPP hand/finger geometry belongs exclusively to PLAYER_GLOVES.
# Keeping it out of ARMS prevents the same palm/fingers being rendered twice.

def side_of(i):
    x, y = pos[i * 3], pos[i * 3 + 1]
    if not (0.30 < y < 1.22):
        return 0
    if x > 0.32:
        s = 'l_'
    elif x < -0.32:
        s = 'r_'
    else:
        return 0
    k = max(range(4), key=lambda k: wgt[i * 4 + k])
    bn = tpp_names[bon[i * 4 + k]] if 0 <= bon[i * 4 + k] < len(tpp_names) else ''
    return (1 if s == 'l_' else 2) if bn in ARM and bn.startswith(s) else 0

vside = [side_of(i) for i in range(nv)]

for side, label in [(1, 'left'), (2, 'right')]:
    used = set()
    raw_faces = []
    for t in range(nf):
        tri = fac[t * 3:t * 3 + 3]
        if all(vside[v] == side for v in tri):
            raw_faces.append(list(tri))
            used.update(tri)
    verts = sorted(used)
    remap = {v: i for i, v in enumerate(verts)}
    out_faces = [[remap[v] for v in tri] for tri in raw_faces]
    nvo, nfo = len(verts), len(out_faces)
    assert nvo < 65535
    dst = os.path.join(DL2, f'mishty_fpp_{label}.bin')
    with open(dst, 'wb') as o:
        o.write(struct.pack('<i', 1))
        o.write(struct.pack('<2i', nvo, nfo))
        for i in verts:
            o.write(struct.pack('<3f', *pos[i * 3:i * 3 + 3]))
        for i in verts:
            o.write(struct.pack('<3f', *nrm[i * 3:i * 3 + 3]))
        for i in verts:
            o.write(struct.pack('<2f', *uv0[i * 2:i * 2 + 2]))
        for i in verts:
            b4 = [bone_map[bon[i * 4 + k]] if 0 <= bon[i * 4 + k] < len(bone_map) else 0 for k in range(4)]
            o.write(struct.pack('<4i', *b4))
        for i in verts:
            o.write(struct.pack('<4f', *wgt[i * 4:i * 4 + 4]))
        for tri in out_faces:
            o.write(struct.pack('<3H', *tri))
    xs = [pos[i * 3] for i in verts]; ys = [pos[i * 3 + 1] for i in verts]
    print(label, 'verts', nvo, 'faces', nfo, 'x', round(min(xs), 3), round(max(xs), 3),
          'y', round(min(ys), 3), round(max(ys), 3), '->', dst)
