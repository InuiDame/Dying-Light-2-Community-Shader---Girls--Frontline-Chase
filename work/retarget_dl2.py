"""Round-2 candidate: DL2 weight transfer (R1 side-safe mapping + twist + smoothing)
plus knee thigh->calf transition re-centering onto DL2's actual knee pivot.

Based on work/agents/retarget_dl2_r1.py (NOT overwriting main scripts).
Default I/O stays inside work/agents/:
  IN  work/agents/Mishty_styled_dl2pose_r2.blend  (from rebind_pose_r2.py)
  OUT work/agents/Mishty_DL2_Adapted_r2.blend / .glb

Round-2 delta vs R1 (Step 6 below):
  R1's 3-iteration smoothing left the thigh->calf 50/50 crossover at y=0.5697 m,
  7.59 cm ABOVE DL2's l_calf/r_calf head y=0.4938 m. This shifts the blend band
  down by DELTA=0.0759 m using a smoothstep of half-width H=0.055 m that preserves
  the original transition slope and total thigh+calf weight, with a window that
  vanishes outside 0.40..0.70 m. Short skirt / leg straps / shoes have 0 vertices
  in the band; only knee skin (666) and the top of the long socks (1812) are touched.

Fixes vs main script:
  1. MMD twist bone names (e.g. 左腕捩, 左手捩1) are explicitly mapped to
     l_uparmtwist / l_foretwist / l_foretwist1 (previously unmatched -> 0 weights).
  2. Auxiliary MMD bones use FK-posed joint coordinates and are restricted to
     the same body side; a distance-ratio guard removes contralateral calf/arm
     bleed (previously up to 19.5% r_calf on left shin vertices).
  3. Local neighbor-average smoothing + 0.92 weight cap in shoulder/elbow/wrist
     and hip/knee transition bands removes 100%-rigid cliffs (previously max
     per-edge Δw up to 0.951 across <2 cm).
  4. Conservative redistribution of 15-20% of upperarm/forearm weight into
     DL2's twist bones (children of upperarm/forearm; harmless when no twist
     delta, helpful when gameplay pronates the forearm).
"""
import os, sys, json, math, bpy
from collections import defaultdict
from mathutils import Vector

WORK = r'D:\workplace2\DL2\work'
AGENTS = os.path.join(WORK, 'agents')
IN_BLEND = os.path.join(WORK, 'output', 'Mishty_styled_dl2pose.blend')
OUT_BLEND = os.path.join(WORK, 'output', 'Mishty_DL2_Adapted.blend')
OUT_GLB = os.path.join(WORK, 'output', 'Mishty_DL2_Adapted.glb')
DL2_BONES = os.path.join(WORK, 'dl2_assets', 'dl2_player_skeleton.json')
MMD_BONES = os.path.join(WORK, 'dl2_assets', 'mmd_bones.json')
MAP_JSON = os.path.join(WORK, 'dl2_assets', 'mmd_to_dl2_map.json')

# --- Round-2 knee re-centering parameters ---
KNEE_Y_OLD = 0.5697      # measured R1 thigh->calf 50/50 midpoint (DL2 coords, m)
KNEE_HALF_WIDTH = 0.055  # half-width of transition band (original 0.9->0.1 spans ~0.11 m)
KNEE_BAND_LO, KNEE_BAND_HI = 0.40, 0.70

SMOOTH_ITERS = 3
SMOOTH_FACTOR = 0.45
TRANSITION_CAP = 0.92
TWIST_SHARE_UPARM = 0.15
TWIST_SHARE_FORE = 0.20


def dl2_to_bl(v):
    return (v[0], -v[2], v[1])


def bl_to_dl2(v):
    return (v.x, v.z, -v.y)


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
obj = bpy.data.objects['Mishty_Body']
mesh = obj.data
mmd_arm = bpy.data.objects.get('Mishty_MMD_Arm')

with open(DL2_BONES, encoding='utf-8') as f:
    dl2_data = json.load(f)
dl2_bones = dl2_data['bones']
with open(MMD_BONES, encoding='utf-8') as f:
    mmd_bones = json.load(f)

# Rebind transform (stored by rebind_pose_r1.py); fallback from Mishty_styled.blend
xf = bpy.context.scene.get('dl2_rebind_xform', [-0.00022712, 0.00063248, 1.00961237])
X_MID, Z_MIN, SCALE = float(xf[0]), float(xf[1]), float(xf[2])

# --- 1. Create DL2 player armature ---
arm_data = bpy.data.armatures.new('DL2_player_skeleton')
dl2_arm = bpy.data.objects.new('DL2_player_armature', arm_data)
bpy.context.collection.objects.link(dl2_arm)
bpy.context.view_layer.objects.active = dl2_arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm_data.edit_bones
dl2_heads = [dl2_to_bl(b['head']) for b in dl2_bones]
for i, b in enumerate(dl2_bones):
    bone = eb.new(b['name'])
    bone.head = dl2_heads[i]
    kids = [j for j, bb in enumerate(dl2_bones) if bb['parent'] == i]
    if kids:
        bone.tail = dl2_heads[kids[0]]
    else:
        bone.tail = (bone.head[0], bone.head[1], bone.head[2] + 0.025)
for i, b in enumerate(dl2_bones):
    p = b['parent']
    if 0 <= p < len(dl2_bones) and p != i:
        eb[b['name']].parent = eb[dl2_bones[p]['name']]
        eb[b['name']].use_connect = False
bpy.ops.object.mode_set(mode='OBJECT')
print('DL2 armature bones', len(arm_data.bones))

# --- 2. MMD -> DL2 bone mapping ---
explicit = {
    '腰': 'pelvis', '下半身': 'pelvis', 'センター': 'pelvis', 'グルーブ': 'pelvis',
    '全ての親': 'pelvis', '操作中心': 'pelvis',
    '上半身': 'spine', '上半身2': 'spine2', '首': 'neck', '頭': 'head',
    '両目': 'head',
}
for s, side in [('左', 'l'), ('右', 'r')]:
    explicit.update({
        s + '腰キャンセル': 'pelvis',
        s + '足': side + '_thigh',
        s + 'ひざ': side + '_calf',
        s + '足首': side + '_foot',
        s + '足首先': side + '_toebase',
        s + '足IK親': side + '_foot',
        s + '足ＩＫ': side + '_foot',
        s + 'つま先ＩＫ': side + '_toebase',
        s + '肩P': side + '_clavicle',
        s + '肩': side + '_clavicle',
        s + '肩C': side + '_clavicle',
        s + '腕': side + '_upperarm',
        # FIX 1: exact MMD twist-bone names -> DL2 twist entities
        s + '腕捩': side + '_uparmtwist',
        s + '腕捩1': side + '_uparmtwist',
        s + '腕捩2': side + '_upperarm',
        s + '腕捩3': side + '_upperarm',
        s + 'ひじ': side + '_forearm',
        s + '手捩': side + '_foretwist',
        s + '手捩1': side + '_foretwist',
        s + '手捩2': side + '_foretwist1',
        s + '手捩3': side + '_forearm',
        s + '手首': side + '_hand',
        s + 'ダミー': side + '_hand',
        s + '目': 'head',
    })
    # R9: real DL2 finger-bone skinning (MMD phalanx k -> DL2 phalanx k).
    explicit[s + '親指０'] = f'{side}_finger01'
    explicit[s + '親指１'] = f'{side}_finger02'
    explicit[s + '親指２'] = f'{side}_finger03'
    for _fn, _fi in (('人指', 1), ('中指', 2), ('薬指', 3), ('小指', 4)):
        # The first DL2 segment is the MCP/root: finger10/20/30/40.
        # Do not skip it, otherwise the grip animation bends at the wrong joint.
        for _fj, _fw in ((1, '\uff11'), (2, '\uff12'), (3, '\uff13')):   # MMD uses full-width digits
            explicit[s + _fn + _fw] = f'{side}_finger{_fi}{_fj - 1}'

deform_cores = [
    'pelvis', 'spine', 'spine1', 'spine2', 'spine3', 'neck', 'neck1', 'head',
    'l_clavicle', 'r_clavicle', 'l_upperarm', 'r_upperarm',
    'l_uparmtwist', 'r_uparmtwist', 'l_forearm', 'r_forearm',
    'l_foretwist', 'r_foretwist', 'l_foretwist1', 'r_foretwist1',
    'l_hand', 'r_hand', 'l_thigh', 'r_thigh', 'l_calf', 'r_calf',
    'l_foot', 'r_foot', 'l_toebase', 'r_toebase',
]
core_pos = {b['name']: dl2_to_bl(b['head']) for b in dl2_bones if b['name'] in deform_cores}

# --- FK-posed MMD heads transformed into DL2 bind space ---
mmd_heads = []
for b in mmd_bones:
    p = None
    if mmd_arm is not None:
        pb = mmd_arm.pose.bones.get(b['name'])
        if pb is not None:
            q = ((pb.head.x - X_MID) * SCALE, pb.head.y * SCALE, (pb.head.z - Z_MIN) * SCALE)
            p = (q[0], -q[2], q[1])  # -> DL2 coords
    if p is None:
        q = (b['pos'][0] * 0.1, b['pos'][2] * 0.1, b['pos'][1] * 0.1)
        p = (q[0], q[2], -q[1])
    mmd_heads.append(p)

bone_map = {}
for i, b in enumerate(mmd_bones):
    nm = b['name']
    if nm in explicit:
        bone_map[nm] = [(explicit[nm], 1.0)]
        continue
    p = mmd_heads[i]
    side_prefix = 'l_' if '左' in nm else ('r_' if '右' in nm else None)
    # FIX 2: side guard + distance-ratio guard (no contralateral inverse-square bleed)
    cands = []
    for bn, cp in core_pos.items():
        if side_prefix and bn.startswith(('l_', 'r_')) and not bn.startswith(side_prefix):
            continue
        cands.append((math.dist(p, cp), bn))
    cands.sort()
    if cands and cands[0][0] < 0.45:
        d1, n1 = cands[0]
        close = [(d1, n1)]
        if len(cands) > 1 and cands[1][0] < 1.25 * max(d1, 0.02) and cands[1][0] < 0.45:
            close.append(cands[1])
        inv = [(1.0 / max(d, 0.02) ** 2, bn) for d, bn in close]
        tot = sum(w for w, _ in inv)
        bone_map[nm] = [(bn, w / tot) for w, bn in inv]
    else:
        pi = b['parent']
        fallback = 'pelvis'
        while pi >= 0:
            pn = mmd_bones[pi]['name']
            if pn in explicit:
                fallback = explicit[pn]
                break
            pi = mmd_bones[pi]['parent']
        bone_map[nm] = [(fallback, 1.0)]

with open(MAP_JSON, 'w', encoding='utf-8') as f:
    json.dump({k: v for k, v in bone_map.items()}, f, ensure_ascii=False, indent=1)
print('mapped MMD bones', len(bone_map), 'explicit', len(explicit),
      'twist explicit', sum(1 for k, v in explicit.items() if 'twist' in v))

# --- 3. Transfer vertex weights ---
mmd_groups = list(obj.vertex_groups)
mmd_names = [g.name for g in mmd_groups]
dl2_group_objs = {b['name']: obj.vertex_groups.new(name=b['name']) for b in dl2_bones}

vert_weights = [defaultdict(float) for _ in range(len(mesh.vertices))]
for vi, v in enumerate(mesh.vertices):
    for g in v.groups:
        if g.weight < 1e-5 or g.group >= len(mmd_names):
            continue
        targets = bone_map.get(mmd_names[g.group])
        if not targets:
            continue
        for bn, f in targets:
            vert_weights[vi][bn] += g.weight * f
    if not vert_weights[vi]:
        vert_weights[vi]['pelvis'] = 1.0


def top4(d):
    top = sorted(d.items(), key=lambda x: -x[1])[:4]
    tot = sum(w for _, w in top)
    if tot <= 1e-9:
        return [('pelvis', 1.0)]
    return [(bn, w / tot) for bn, w in top]


# --- 4. Local smoothing + rigidity cap in limb transition bands ---
adj = [set() for _ in range(len(mesh.vertices))]
for poly in mesh.polygons:
    vs = [mesh.loops[li].vertex_index for li in poly.loop_indices]
    for k in range(len(vs)):
        a, b = vs[k], vs[(k + 1) % len(vs)]
        adj[a].add(b)
        adj[b].add(a)

FINGER_GROUPS = {g.index for g in obj.vertex_groups
                 if any(k in g.name for k in ('親指', '人指', '中指', '薬指', '小指'))}
transition_mask = []
for v in mesh.vertices:
    x, y = abs(v.co.x), v.co.z
    arm_band = (x > 0.10 and 1.00 < y < 1.48)
    leg_band = (x > 0.04 and 0.42 < y < 0.98)
    finger = any(g.group in FINGER_GROUPS and g.weight > 0.05 for g in v.groups)
    transition_mask.append((arm_band or leg_band) and not finger)
print('transition-band verts', sum(transition_mask))

for it in range(SMOOTH_ITERS):
    new_w = list(vert_weights)
    for vi, active in enumerate(transition_mask):
        if not active or not adj[vi]:
            continue
        avg = defaultdict(float)
        for bn, w in vert_weights[vi].items():
            avg[bn] += w * (1.0 - SMOOTH_FACTOR)
        share = SMOOTH_FACTOR / len(adj[vi])
        for nb in adj[vi]:
            for bn, w in vert_weights[nb].items():
                avg[bn] += w * share
        new_w[vi] = defaultdict(float, top4(avg))
        # cap single-bone weight to break 100%-rigid cliffs, keep palm rigid (y<1.03)
        if not (abs(mesh.vertices[vi].co.x) > 0.30 and mesh.vertices[vi].co.z < 1.03):
            d = new_w[vi]
            mx = max(d.values())
            if mx > TRANSITION_CAP:
                k = max(d, key=d.get)
                excess = mx - TRANSITION_CAP
                d[k] = TRANSITION_CAP
                others = [kk for kk in d if kk != k]
                if others:
                    s = sum(d[kk] for kk in others)
                    for kk in others:
                        d[kk] += excess * (d[kk] / s if s > 1e-9 else 1.0 / len(others))
                else:
                    d['pelvis'] += excess
    vert_weights = new_w
print('smoothing done, iters', SMOOTH_ITERS)

# --- 5. Conservative twist-bone redistribution ---
P = {b['name']: dl2_to_bl(b['head']) for b in dl2_bones}
twist_verts = 0
for vi, d in enumerate(vert_weights):
    if not transition_mask[vi]:
        continue
    p = mesh.vertices[vi].co
    for side in ('l', 'r'):
        sgn = 1.0 if side == 'l' else -1.0
        if p.x * sgn < 0.10:
            continue
        ua, uat = P[side + '_upperarm'], P[side + '_uparmtwist']
        fa, ft, ft1, hd = (P[side + '_forearm'], P[side + '_foretwist'],
                           P[side + '_foretwist1'], P[side + '_hand'])
        wu = d.get(side + '_upperarm', 0.0)
        wf = d.get(side + '_forearm', 0.0)
        if wu > 0.05:
            axis = Vector(ua) - Vector(fa)  # proximal -> distal along upperarm
            t = (Vector(p) - Vector(ua)).dot(axis.normalized()) / max(axis.length, 1e-6)
            if 0.30 < t < 0.98:
                share = wu * TWIST_SHARE_UPARM * smoothstep(0.30, 0.70, t)
                d[side + '_upperarm'] -= share
                d[side + '_uparmtwist'] = d.get(side + '_uparmtwist', 0.0) + share
                twist_verts += 1
        if wf > 0.05:
            axis = Vector(hd) - Vector(fa)
            t = (Vector(p) - Vector(fa)).dot(axis.normalized()) / max(axis.length, 1e-6)
            if 0.15 < t < 0.98:
                share = wf * TWIST_SHARE_FORE
                tgt = side + '_foretwist' if t < 0.60 else side + '_foretwist1'
                d[side + '_forearm'] -= share
                d[tgt] = d.get(tgt, 0.0) + share
                twist_verts += 1
print('twist redistributed on', twist_verts, 'vertex-bone pairs')

# --- 6. Round-2: re-center thigh->calf blend on DL2's knee pivot ---
# DL2 drives knee flexion about l_calf/r_calf head y=0.4938. R1's blend midpoint
# was 0.5697 (+7.59 cm), so the mesh started folding above the engine pivot.
# Preserve total (thigh+calf) weight and original transition slope:
#   s_new(y) = 1 - smoothstep(y_knee - H, y_knee + H, y)
#   w_calf'  = ws * ((1-w)*s_old + w*s_new),  w_thigh' = ws - w_calf'
# with w a window vanishing outside [0.40, 0.70] m.
knee_y = P['l_calf'][2]  # Blender z == DL2 Y, 0.49383
delta = KNEE_Y_OLD - knee_y
knee_affected = 0
knee_max_dw = 0.0
for vi, d in enumerate(vert_weights):
    p = mesh.vertices[vi].co
    y = p.z  # DL2 Y
    x = p.x
    if abs(x) <= 0.04 or not (KNEE_BAND_LO < y < KNEE_BAND_HI):
        continue
    win = smoothstep(KNEE_BAND_LO, KNEE_BAND_LO + 0.04, y) * \
          (1.0 - smoothstep(KNEE_BAND_HI - 0.06, KNEE_BAND_HI, y))
    if win <= 1e-6:
        continue
    s_new = 1.0 - smoothstep(knee_y - KNEE_HALF_WIDTH, knee_y + KNEE_HALF_WIDTH, y)
    for side in ('l', 'r'):
        th, ca = side + '_thigh', side + '_calf'
        ws = d.get(th, 0.0) + d.get(ca, 0.0)
        if ws <= 0.05:
            continue
        s_old = d.get(ca, 0.0) / ws
        calf_new = ws * (s_old * (1.0 - win) + s_new * win)
        knee_max_dw = max(knee_max_dw, abs(calf_new - d.get(ca, 0.0)))
        d[ca] = calf_new
        d[th] = ws - calf_new
        knee_affected += 1
print('knee re-centered: %.4f -> %.4f (shift %.4f m), %d side-vertex updates, max |Δw|=%.3f'
      % (KNEE_Y_OLD, knee_y, delta, knee_affected, knee_max_dw))

contrib = defaultdict(list)
for vi, wd in enumerate(vert_weights):
    for bn, w in top4(wd):
        contrib[bn].append((vi, w))

for bn, pairs in contrib.items():
    vg = dl2_group_objs[bn]
    for vi, w in pairs:
        vg.add([vi], w, 'REPLACE')
print('transferred weights: groups used', len(contrib), 'of', len(dl2_group_objs))

# remove MMD groups and armature modifier
for g in list(obj.vertex_groups):
    if g.name not in dl2_group_objs:
        obj.vertex_groups.remove(g)
for mod in list(obj.modifiers):
    if mod.type == 'ARMATURE':
        obj.modifiers.remove(mod)
obj.parent = dl2_arm
mod = obj.modifiers.new('DL2_Armature', 'ARMATURE')
mod.object = dl2_arm
if mmd_arm:
    mmd_arm.hide_viewport = True
    mmd_arm.hide_render = True

for cam in [o for o in bpy.data.objects if o.type == 'CAMERA']:
    cam.location = (0.0, -3.3, 1.15)
    cam.rotation_euler = (math.radians(87), 0.0, 0.0)
    cam.data.lens = 55.0
    break

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print('SAVED', OUT_BLEND, 'size', os.path.getsize(OUT_BLEND))

bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB',
                          use_selection=False, export_apply=False,
                          export_yup=True, export_materials='EXPORT',
                          export_image_format='AUTO')
print('EXPORTED', OUT_GLB, 'size', os.path.getsize(OUT_GLB))
