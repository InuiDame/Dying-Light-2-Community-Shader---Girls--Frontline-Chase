"""Extract Mishty's hands+wrist cuffs into FPP hand mesh interchanges.

DL2 first-person hands are rendered from `player_hands_fpp_a.msh` (PLAYER_GLOVES
slot) and `player_default_gloves_fpp.msh` (pilgrim default outfit), NOT only
from `player_forearm_*_long_fpp.msh`. Those two resources were hidden in earlier
rounds, which is why first-person view had no hands at all.
"""
import os, struct, json

WORK = r'D:\workplace2\DL2\work'
DL2 = os.path.join(WORK, 'dl2_assets')
NR = os.path.join(DL2, 'nightrunner')
INTER = os.path.join(DL2, 'mishty_dl2_interchange.bin')

tpp_names = [e['name'] for e in json.load(open(os.path.join(NR, 'player_default_torso_tpp.mesh.json'), encoding='utf-8'))['entities']]
bone_fallback = {'player_collar_bn_neck1': 'neck1', 'player_collar_bn_l': 'l_clavicle',
                 'player_collar_bn_r': 'r_clavicle', 'player_collar_bn_fn': 'spine3',
                 'player_default_torso_tpp': 'pelvis'}

def build(fpp_json, dst):
    fpp_names = [e['name'] for e in json.load(open(os.path.join(NR, fpp_json), encoding='utf-8'))['entities']]
    fpp_idx = {n: i for i, n in enumerate(fpp_names)}
    bmap = [fpp_idx.get(n, fpp_idx.get(bone_fallback.get(n, 'pelvis'), 0)) for n in tpp_names]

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
    nf = len(fac) // 3
    HAND = {'l_hand', 'r_hand', 'l_foretwist1', 'r_foretwist1'}
    HAND |= {sd + 'finger' + f for sd in ('l_', 'r_') for f in ('01','02','03','10','11','12','20','21','22','30','31','32','40','41','42')}

    def is_hand(i):
        x, y = pos[i * 3], pos[i * 3 + 1]
        if abs(x) < 0.36 or not (0.82 < y < 1.10):
            return False
        k = max(range(4), key=lambda k: wgt[i * 4 + k])
        bn = tpp_names[bon[i * 4 + k]] if 0 <= bon[i * 4 + k] < len(tpp_names) else ''
        return bn in HAND

    used = set(); raw = []
    for t in range(nf):
        tri = list(fac[t * 3:t * 3 + 3])
        if all(is_hand(v) for v in tri):
            raw.append(tri); used.update(tri)
    verts = sorted(used)
    remap = {v: i for i, v in enumerate(verts)}
    faces = [[remap[v] for v in tri] for tri in raw]
    nvo, nfo = len(verts), len(faces)
    assert nvo < 65535
    with open(dst, 'wb') as o:
        o.write(struct.pack('<i', 1))
        o.write(struct.pack('<2i', nvo, nfo))
        for i in verts: o.write(struct.pack('<3f', *pos[i * 3:i * 3 + 3]))
        for i in verts: o.write(struct.pack('<3f', *nrm[i * 3:i * 3 + 3]))
        for i in verts: o.write(struct.pack('<2f', *uv0[i * 2:i * 2 + 2]))
        for i in verts:
            o.write(struct.pack('<4i', *[bmap[bon[i * 4 + k]] if 0 <= bon[i * 4 + k] < len(bmap) else 0 for k in range(4)]))
        for i in verts: o.write(struct.pack('<4f', *wgt[i * 4:i * 4 + 4]))
        for tri in faces: o.write(struct.pack('<3H', *tri))
    print(os.path.basename(dst), 'verts', nvo, 'faces', nfo, 'entities', len(fpp_names))

build('player_hands_fpp_a.mesh.json', os.path.join(DL2, 'mishty_fpp_hands_a.bin'))
build('player_default_gloves_fpp.mesh.json', os.path.join(DL2, 'mishty_fpp_gloves.bin'))
