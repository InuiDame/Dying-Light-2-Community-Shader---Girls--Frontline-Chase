"""Robustly extract MMD bone names/positions/parents from GF2 PMX."""
import struct, json

P = r'D:\workplace2\DL2\work\Mishty_米什缇01皮肤\GirlsFrontline MishtySSR0101.pmx'
OUT = r'D:\workplace2\DL2\work\dl2_assets\mmd_bones.json'
BONE_START = 5755896   # after 22 textures + 42 materials
BC = 446

b = open(P, 'rb').read()

def txt(o):
    if o < 0 or o + 4 > len(b): return None
    n = struct.unpack_from('<i', b, o)[0]
    if n < 0 or n > 200 or o + 4 + n > len(b): return None
    s = b[o+4:o+4+n].decode('utf-16-le', errors='replace').replace('\x00', '')
    if any(ord(c) < 32 and ord(c) != 10 for c in s): return None
    return (o + 4 + n, s)

def is_bone_start(o):
    r1 = txt(o)
    if not r1 or not r1[1]: return False  # bone name must be non-empty
    r2 = txt(r1[0])
    if not r2: return False
    o3 = r2[0]
    if o3 + 24 > len(b): return False
    pos = struct.unpack_from('<3f', b, o3)
    if any(abs(x) > 1000 for x in pos): return False
    par = struct.unpack_from('<h', b, o3 + 12)[0]
    layer = struct.unpack_from('<i', b, o3 + 14)[0]
    return -1 <= par < BC and 0 <= layer <= 100

o = BONE_START
bones, resyncs = [], []
for i in range(BC):
    if not is_bone_start(o):
        start = o
        while o + 4 <= len(b) and not is_bone_start(o): o += 1
        resyncs.append((i, start, o, o - start))
    if not is_bone_start(o):
        print('cannot resync at bone', i); break
    o1, s1 = txt(o)
    o2, s2 = txt(o1)
    pos = struct.unpack_from('<3f', b, o2); o = o2 + 12
    par = struct.unpack_from('<h', b, o)[0]; o += 2
    lay = struct.unpack_from('<i', b, o)[0]; o += 4
    fl = struct.unpack_from('<H', b, o)[0]; o += 2
    if fl & 1:
        t = struct.unpack_from('<h', b, o)[0]; o += 2
    else:
        t = struct.unpack_from('<3f', b, o); o += 12
    if fl & (0x0100 | 0x0200): o += 6
    if fl & 0x0400: o += 12
    if fl & 0x0800: o += 24
    bones.append({'index': i, 'name': s1, 'name_en': s2, 'pos': pos, 'parent': par,
                  'flags': fl, 'layer': lay, 'tail': t})

print('parsed', len(bones), 'resyncs', len(resyncs), 'end', o)
for r in resyncs[:30]: print(' resync', r)
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(bones, f, ensure_ascii=False, indent=1)
