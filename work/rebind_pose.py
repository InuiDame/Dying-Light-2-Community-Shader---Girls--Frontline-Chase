"""Round-2 candidate: FK rebind + arm joint-pivot compensation (distal-rigid, softened lateral ramp).

Based on work/agents/rebind_pose_r1.py (NOT overwriting main scripts). Outputs only to work/agents/.
Round-2 delta vs R1:
  1. LATERAL_RAMP_X 0.16 -> 0.22 m: reduces shoulder/axilla mask gradient
     (R1 caused 810 edges >1.5x stretch, max 1.61 cm, in shoulder/collar band).
  2. Distal hand/fingers become a rigid translation (band/mask/t/distal -> 1 when
     dw>0.70, |x|>0.30, y<1.10): removes differential shear that flipped 743 finger/nail
     face normals in R1 (443 FingerNails + 300 BodySkin).
  Arm SAFETY_X/Y and shoulder/wrist pivot deltas are UNCHANGED: R1 clearance at 20/25/30 deg
  adduction is 9.1 / 5.7 / 2.6 cm (L) with no thigh/skirt penetration, so no extra outward offset.

Root cause addressed:
  FK direction alignment is 100% accurate, but MMD shoulder/clavicle length is
  0.441x DL2 and upperarm 0.773x DL2. After 100% FK the arm *directions* match
  while every joint pivot is displaced inward by 8.7 cm (upperarm), 13.0 cm
  (forearm), 12.9 cm (hand) and +6.3 cm too high. This script shifts the arm
  mesh smoothly onto DL2's joint pivots after the FK bake.

Tunables (see r1_geometry_findings.md for the quantitative derivation):
  FK_ALPHA      : 1.0 = exact DL2 direction match (recommended with pivot comp.)
                  0.65 = alternative if pivot compensation is disabled
  ARM_PIVOT_COMP: enable smooth outward/downward joint-pivot compensation
  SAFETY_X      : extra outward clearance (m) on forearm/hand to avoid thigh clip
"""
import os, json, math, bpy
from mathutils import Vector, Matrix, Quaternion

WORK = r'D:\workplace2\DL2\work'
AGENTS = os.path.join(WORK, 'agents')
IN_BLEND = os.path.join(WORK, 'output', 'Mishty_styled.blend')
OUT_BLEND = os.path.join(WORK, 'output', 'Mishty_styled_dl2pose.blend')

FK_ALPHA = 1.0
ARM_PIVOT_COMP = True
# DL2-space (X left, Y up, Z front) deltas needed: MMD_head -> DL2_head
DX_SHOULDER, DX_WRIST = 0.087, 0.115
DY_SHOULDER, DY_WRIST = -0.011, -0.063
DZ_SHOULDER, DZ_WRIST = -0.018, -0.016
SAFETY_X = 0.020          # extra +X outward on forearm/hand
SAFETY_Y = -0.010         # extra downward to match handholder height

mmd = json.load(open(os.path.join(WORK, 'dl2_assets', 'mmd_bones.json'), encoding='utf-8'))
dl2 = json.load(open(os.path.join(WORK, 'dl2_assets', 'dl2_player_skeleton.json'), encoding='utf-8'))
dl2_by_name = {b['name']: b for b in dl2['bones']}

bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
obj = bpy.data.objects['Mishty_Body']
mesh = obj.data
arm = bpy.data.objects['Mishty_MMD_Arm']


def dl2_to_bl(v):
    return Vector((v[0], -v[2], v[1]))


def dl2_dir(a, b):
    v = dl2_to_bl(dl2_by_name[b]['head']) - dl2_to_bl(dl2_by_name[a]['head'])
    return v.normalized() if v.length > 1e-6 else None


chains = [
    ('上半身', '上半身2', 'spine', 'spine1'),
    ('上半身2', '首', 'spine2', 'spine3'),
    ('首', '頭', 'neck', 'neck1'),
]
for s, pre in [('左', 'l'), ('右', 'r')]:
    chains += [
        (s + '肩', s + '腕', pre + '_clavicle', pre + '_upperarm'),
        (s + '腕', s + 'ひじ', pre + '_upperarm', pre + '_forearm'),
        (s + 'ひじ', s + '手首', pre + '_forearm', pre + '_hand'),
        (s + '手首', s + '人指１', pre + '_hand', pre + '_handholder'),
        (s + '足', s + 'ひざ', pre + '_thigh', pre + '_calf'),
        (s + 'ひざ', s + '足首', pre + '_calf', pre + '_foot'),
        (s + '足首', s + '足首先', pre + '_foot', pre + '_toebase'),
    ]

depth = {}


def get_depth(i):
    if i in depth:
        return depth[i]
    p = mmd[i]['parent']
    depth[i] = 0 if p < 0 else get_depth(p) + 1
    return depth[i]


order = sorted(range(len(mmd)), key=get_depth)
mi = {b['name']: i for i, b in enumerate(mmd)}
by_depth = {mi[c[0]]: c for c in chains if c[0] in mi}

bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
for pb in arm.pose.bones:
    pb.rotation_mode = 'QUATERNION'

rot_log = []
for i in order:
    c = by_depth.get(i)
    if not c:
        continue
    mn, mchild, dn, dchild = c
    pb = arm.pose.bones.get(mn)
    cb = arm.pose.bones.get(mchild)
    if pb is None or cb is None:
        continue
    bpy.context.view_layer.update()
    cur_dir = (cb.head - pb.head).normalized()
    dst_dir = dl2_dir(dn, dchild)
    if dst_dir is None or cur_dir.length < 1e-6:
        continue
    dot = max(-1.0, min(1.0, cur_dir.dot(dst_dir)))
    ang = math.degrees(math.acos(dot))
    if ang < 0.3:
        continue
    q = cur_dir.rotation_difference(dst_dir)
    if FK_ALPHA < 1.0:
        q = q.slerp(Quaternion((1.0, 0.0, 0.0, 0.0)), 1.0 - FK_ALPHA)
    head = pb.matrix.translation.copy()
    new_rot = q.to_matrix() @ pb.matrix.to_3x3()
    pb.matrix = Matrix.Translation(head) @ new_rot.to_4x4()
    rot_log.append((mn, dn, round(ang, 1), round(ang * FK_ALPHA, 1)))

bpy.context.view_layer.update()
bpy.ops.object.mode_set(mode='OBJECT')
print('aligned', len(rot_log), 'FK joints (alpha=%.2f):' % FK_ALPHA, rot_log)

# --- merge MMD IK / control / D-chain weights into deform groups before baking ---
IK_MERGE = {
    '左足IK親': '左足', '右足IK親': '右足',
    '左足ＩＫ': '左足首', '右足ＩＫ': '右足首',
    '左つま先ＩＫ': '左足首先', '右つま先ＩＫ': '右足首先',
    'センター': '上半身', 'グルーブ': '上半身',
    '操作中心': '上半身', '全ての親': '上半身',
    '左足D': '左足', '右足D': '右足',
    '左ひざD': '左ひざ', '右ひざD': '右ひざ',
    '左足首D': '左足首', '右足首D': '右足首',
    '左足先EX': '左足首先', '右足先EX': '右足首先',
}
groups = obj.vertex_groups
for src, dst in IK_MERGE.items():
    sg, dg = groups.get(src), groups.get(dst)
    if sg is None or dg is None:
        continue
    moved = 0
    for v in mesh.vertices:
        for g in v.groups:
            if g.group == sg.index:
                dg.add([v.index], g.weight, 'ADD')
                moved += 1
    groups.remove(sg)
    print('merged IK weights', src, '->', dst, 'verts', moved)

bpy.context.view_layer.objects.active = obj
bpy.ops.object.modifier_apply(modifier='MMD_Armature')
mesh.update()

# --- normalize to DL2 height/ground ---
zs = [v.co.z for v in mesh.vertices]
xs = [v.co.x for v in mesh.vertices]
zmin, zmax = min(zs), max(zs)
scale = 1.80 / (zmax - zmin)
xmid = (min(xs) + max(xs)) * 0.5
for v in mesh.vertices:
    v.co.x = (v.co.x - xmid) * scale
    v.co.y = v.co.y * scale
    v.co.z = (v.co.z - zmin) * scale
mesh.update()
bpy.context.scene['dl2_rebind_xform'] = [xmid, zmin, scale]
print('aligned scale', round(scale, 5), 'xmid', round(xmid, 5), 'zmin', round(zmin, 5))

# ============================================================================
# R9: DL2 upper-limb bind-pose fit (arm segments + articulated fingers)
# ============================================================================
# Up to R8 every finger weight was merged onto l_hand/r_hand and the arm mesh
# was pushed onto DL2's joints with a |x|-keyed ramp.  Consequences:
#   (a) fingers were 100% rigid on the hand bone -> never curl/grip a weapon;
#   (b) the elbow landed ~4 cm off DL2's forearm axis -> odd arm proportions
#       in game;  (c) the R6/R8 hand edits were axis-aligned hacks.
# R9 re-fits the MESH onto DL2's bind skeleton exactly like a skin deformer:
# each MMD upper-limb bone gets a similarity transform that maps its joint
# onto the matching DL2 joint (shared joints map identically from both sides,
# so the deformation is continuous by construction) and each vertex is
# displaced by its MMD bone weights:
#   upperarm : axial stretch |E-U|/|Jel-Jsh|   (MMD 0.2315 -> DL2 0.2990 m)
#   forearm  : axial scale   |H-E|/|Jwr-Jel|
#   hand     : palm-frame similarity (uniform scale + palm-roll rotation)
#   fingers  : 3 phalanges each, per-phalanx rotation + axial length match
# After this the fingers can be skinned to l/r_finger** and will follow the
# game's grip animation on the real DL2 finger joints.
SH = 1.25            # hand similarity scale (DL2/MMD palm length ratio 1.397)
FINGER_PERP = 1.12   # finger thickness factor (anime thin fingers -> DL2 volume)
ARM_PERP = 1.03      # mild uniform thickening of upperarm/forearm
DISTAL_RATIO = 0.72  # DL2 distal phalanx length / middle phalanx length


def _smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


_DLXF = {b['name']: Vector(b['head']) for b in dl2['bones']}


def _bdl2(name):
    """Normalized DL2-space position of the FK-posed MMD bone head."""
    pb = arm.pose.bones[name]
    h = pb.head
    return Vector(((h.x - xmid) * scale, (h.z - zmin) * scale, -h.y * scale))


def _norm_bl(v):
    return Vector(((v.x - xmid) * scale, (v.z - zmin) * scale, -v.y * scale))


def _bdl2_tip(name):
    """DL2-space position of the MMD bone tip (distal phalanx end).

    The PMX importer stored the distal-bone offset vector as an absolute tail
    (~1.2 m away), so rebuild the tip from the PMX offset magnitude scaled by
    the parent segment's units->metres ratio along the posed bone direction.
    """
    pb = arm.pose.bones[name]
    h = pb.head
    i = mi[name]
    t = mmd[i]['tail']
    if isinstance(t, list) and pb.parent is not None:
        j = i - 1
        while j >= 0 and mmd[j]['name'] != mmd[i]['name']:
            j -= 1
        pj = mmd[mmd[i]['parent']]['pos']
        p = mmd[i]['pos']
        sj = math.sqrt(sum((p[k] - pj[k]) ** 2 for k in range(3)))
        d = h - pb.parent.head
        if sj > 1e-6 and d.length > 1e-6:
            ln = math.sqrt(t[0] ** 2 + t[1] ** 2 + t[2] ** 2) * (d.length / sj)
            return _norm_bl(h + d.normalized() * ln)
    return _norm_bl(h + (h - pb.parent.head if pb.parent is not None else Vector((0, 0, -0.02))))


def _to_bl(v):
    return Vector((v.x, -v.z, v.y))


def _axial(u, k_axial, k_perp):
    u = u.normalized()
    d = k_axial - k_perp
    return Matrix(((k_perp + d * u.x * u.x, d * u.x * u.y, d * u.x * u.z),
                   (d * u.y * u.x, k_perp + d * u.y * u.y, d * u.y * u.z),
                   (d * u.z * u.x, d * u.z * u.y, k_perp + d * u.z * u.z)))


class _Xf:
    __slots__ = ('o', 'a', 'R', 'S')

    def __init__(self, src_o, dst_a, rot, scl):
        self.o = Vector(src_o)
        self.a = Vector(dst_a)
        self.R = rot
        self.S = scl

    def apply(self, p):
        return self.a + self.R @ (self.S @ (p - self.o))


def _frame(origin, primary, across_a, across_b):
    e1 = (primary - origin).normalized()
    v = across_a - across_b
    e2 = (v - e1 * v.dot(e1)).normalized()
    return Matrix((e1, e2, e1.cross(e2))).transposed()


# DL2 has a real MCP/root segment for each non-thumb finger.  Keeping the
# first MMD phalanx on finger10/20/30/40 is required for the game's grip
# animation; mapping directly to finger11/21/... leaves the palm-to-finger
# junction rigid and shifts the first bend distally.
_FING_CHAINS = [
    (('親指０', '親指１', '親指２'), ('01', '02', '03')),
    (('人指１', '人指２', '人指３'), ('10', '11', '12')),
    (('中指１', '中指２', '中指３'), ('20', '21', '22')),
    (('薬指１', '薬指２', '薬指３'), ('30', '31', '32')),
    (('小指１', '小指２', '小指３'), ('40', '41', '42')),
]

TR = {}        # MMD group name -> _Xf
TR_EXT = {}    # side -> upperarm _Xf (shoulder-band spatial blend)
for _s, _p in (('左', 'l_'), ('右', 'r_')):
    J_sh, J_el, J_wr = _bdl2(_s + '腕'), _bdl2(_s + 'ひじ'), _bdl2(_s + '手首')
    U, E, H = _DLXF[_p + 'upperarm'], _DLXF[_p + 'forearm'], _DLXF[_p + 'hand']
    u = J_el - J_sh
    ku = (E - U).length / u.length
    Ru = u.normalized().rotation_difference((E - U).normalized()).to_matrix()
    Xua = _Xf(J_sh, U, Ru, _axial(u, ku, ARM_PERP))
    w = J_wr - J_el
    kf = (H - E).length / w.length
    Rf = w.normalized().rotation_difference((H - E).normalized()).to_matrix()
    Xfa = _Xf(J_el, E, Rf, _axial(w, kf, ARM_PERP))
    Fm = _frame(J_wr, _bdl2(_s + '中指１'), _bdl2(_s + '人指１'), _bdl2(_s + '小指１'))
    Fd = _frame(H, _DLXF[_p + 'finger21'], _DLXF[_p + 'finger11'], _DLXF[_p + 'finger41'])
    Rh = Fd @ Fm.transposed()
    Xha = _Xf(J_wr, H, Rh, Matrix.Identity(3) * SH)
    TR_EXT[_s] = Xua
    for _n in ('肩', '肩P', '肩C', '腕', '腕捩', '腕捩1', '腕捩2', '腕捩3'):
        TR[_s + _n] = Xua
    for _n in ('ひじ', '手捩', '手捩1', '手捩2', '手捩3'):
        TR[_s + _n] = Xfa
    for _n in ('手首', 'ダミー'):
        TR[_s + _n] = Xha
    for (_n0, _n1, _n2), _codes in _FING_CHAINS:
        Ms = [_bdl2(_s + _n) for _n in (_n0, _n1, _n2)]
        Ms.append(_bdl2_tip(_s + _n2))
        Mp = [Xha.apply(m) for m in Ms]
        Dd = [_DLXF[_p + 'finger' + c] for c in _codes]
        for _i, _n in enumerate((_n0, _n1, _n2)):
            ax_src = Ms[_i + 1] - Ms[_i]
            ax_tgt_p = Mp[_i + 1] - Mp[_i]
            tgt = ((Dd[2] - Dd[1]) * DISTAL_RATIO) if _i == 2 else (Dd[_i + 1] - Dd[_i])
            k = tgt.length / ax_src.length
            R = ax_tgt_p.normalized().rotation_difference(tgt.normalized()).to_matrix()
            # source-space transform: T(x) = D_i + (R_i @ Rh) @ S_i @ (x - M_i)
            TR[_s + _n] = _Xf(Ms[_i], Dd[_i], R @ Rh, _axial(ax_src, k, FINGER_PERP))
    print('R9 arm fit %s: upperarm x%.3f perp x%.2f | forearm x%.3f | hand x%.3f | palm-roll %.1f deg'
          % (_s, ku, ARM_PERP, kf, SH, math.degrees(Rh.to_quaternion().angle)))

_gn = [g.name for g in groups]
_moved = 0
_maxd = 0.0
_top = []
for v in mesh.vertices:
    _ws = []
    _tot = 0.0
    _warm = 0.0
    for g in v.groups:
        if g.weight <= 1e-6:
            continue
        _tot += g.weight
        _n = _gn[g.group]
        if _n in TR:
            _ws.append((_n, g.weight))
            _warm += g.weight
    if not _ws or _tot <= 1e-9:
        continue
    p0 = Vector((v.co.x, v.co.z, -v.co.y))     # DL2 space
    acc = Vector((0.0, 0.0, 0.0))
    for _n, wt in _ws:
        acc += (wt / _tot) * (TR[_n].apply(p0) - p0)
    _warm /= _tot
    # shoulder/collar band: cloth-only vertices follow the upperarm offset so the
    # sleeve/arm seam stays closed (R5b finding: cloth and arm skin live on
    # different weight partitions, so weights alone cannot keep them together).
    _band = _smoothstep(0.99, 1.10, p0.y) * (1.0 - _smoothstep(1.50, 1.58, p0.y))
    _lat = _smoothstep(0.04, 0.16, abs(p0.x))
    _wcl = _band * _lat * (1.0 - _smoothstep(0.35, 0.75, _warm))
    if _wcl > 1e-4:
        _sk = '左' if p0.x > 0.0 else '右'
        _ext = TR_EXT[_sk].apply(p0) - p0
        acc = acc * (1.0 - _wcl) + _ext * _wcl
    if acc.length < 1e-7:
        continue
    v.co = _to_bl(p0 + acc)
    _moved += 1
    if acc.length > _maxd:
        _maxd = acc.length
    if acc.length > 0.12:
        _top.append((round(acc.length,3), tuple(round(c,3) for c in p0), tuple(round(c,3) for c in acc),
                     tuple((_n, round(w,2)) for _n, w in sorted(_ws, key=lambda t: -t[1])[:3])))
mesh.update()
print('R9 arm fit applied to %d verts, max displacement %.4f m, >0.12m: %d' % (_moved, _maxd, len(_top)))
for _t in sorted(_top, key=lambda t: -t[0])[:10]:
    print('  BIG', _t)

print('DL2 l_hand BL [0.524, -0.056, 1.004], l_foot [0.182, 0.082, 0.094]')
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print('SAVED', OUT_BLEND, os.path.getsize(OUT_BLEND))
