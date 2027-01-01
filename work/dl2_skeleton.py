"""Parse DL2 player_skeleton.msh part0 from RP6L into a JSON skeleton."""
import struct, json, math, os

PART0 = r'D:\workplace2\DL2\work\dl2_assets\player_skeleton_part0.bin'
OUT = r'D:\workplace2\DL2\work\dl2_assets\dl2_player_skeleton.json'
BASE, STRIDE, COUNT = 128, 208, 271

def mat_mul(a, b):
    # 3x4 row-major affine: rows 0..2, translation in col 3
    out = []
    for r in range(3):
        row = []
        for c in range(4):
            if c < 3:
                row.append(sum(a[r*4+k] * b[k*4+c] for k in range(3)))
            else:
                row.append(sum(a[r*4+k] * b[k*4+3] for k in range(3)) + a[r*4+3])
        out.extend(row)
    return out

def mat_vec(m, v):
    return [sum(m[r*4+k]*v[k] for k in range(3)) + m[r*4+3] for r in range(3)]

b = open(PART0, 'rb').read()
nodes = []
for i in range(COUNT):
    o = BASE + i * STRIDE
    tm = list(struct.unpack_from('<12f', b, o))
    name_ptr = struct.unpack_from('<Q', b, o + 120)[0]
    node_idx, parent = struct.unpack_from('<HH', b, o + 196)
    end = b.find(b'\0', name_ptr - 1)
    name = b[name_ptr - 1:end].decode('ascii', 'replace')
    nodes.append({'index': i, 'name': name, 'parent': parent, 'localTM': tm})

# compute world transforms / head positions
world = [None] * COUNT
def get_world(i):
    if world[i] is not None: return world[i]
    n = nodes[i]
    if n['parent'] == i or n['parent'] >= COUNT:
        world[i] = n['localTM']
    else:
        world[i] = mat_mul(get_world(n['parent']), n['localTM'])
    return world[i]

for n in nodes:
    w = get_world(n['index'])
    n['worldTM'] = w
    n['head'] = [w[3], w[7], w[11]]

children = {}
for n in nodes:
    children.setdefault(n['parent'], []).append(n['index'])
for n in nodes:
    n['children'] = children.get(n['index'], [])

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump({'count': COUNT, 'bones': nodes}, f, indent=1)

# diagnostics: bbox of main humanoid bones, print core chain
core = ['pelvis','hspine','spine','spine1','spine2','spine3','neck','neck1','head',
        'l_clavicle','l_upperarm','l_forearm','l_hand','l_thigh','l_calf','l_foot','l_toebase']
print('wrote', OUT, 'bones', COUNT)
for n in nodes:
    if n['name'] in core:
        print(f"  {n['index']:3d} {n['name']:16s} parent={nodes[n['parent']]['name'] if n['parent']<COUNT else '?':16s} head={[round(x,3) for x in n['head']]}")
hs = [n['head'] for n in nodes if any(n['name'].startswith(p) for p in ('pelvis','spine','head','l_','r_'))]
print('bbox min', [round(min(p[k] for p in hs),3) for k in range(3)], 'max', [round(max(p[k] for p in hs),3) for k in range(3)])
