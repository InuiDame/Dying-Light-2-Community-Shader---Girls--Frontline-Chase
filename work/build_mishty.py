"""Import Mishty PMX into the Faelynn render-style blend and apply its PBR shading."""
import os, sys, json, math, bpy
sys.path.insert(0, r'D:\workplace2\DL2\work')
import pmx_parser

WORK = r'D:\workplace2\DL2\work'
PMX = os.path.join(WORK, 'Mishty_米什缇01皮肤', 'GirlsFrontline MishtySSR0101.pmx')
TEX_ROOT = os.path.join(WORK, 'Mishty_米什缇01皮肤')
BASE_BLEND = os.path.join(WORK, 'blend', '芙铃 少前2渲染还原.blend')
OUT_BLEND = os.path.join(WORK, 'output', 'Mishty_styled.blend')
MMD_BONES = os.path.join(WORK, 'dl2_assets', 'mmd_bones.json')

SCALE = 0.1  # MMD units -> meters (~16 units -> 1.6 m)

def to_bl(v):
    # GF2 PMX faces -Z, +X is character left, +Y up; DL2/Blender faces -Y, +X left, +Z up
    return (v[0] * SCALE, v[2] * SCALE, v[1] * SCALE)

# --- index texture files ---
tex_index = {}
for root, dirs, files in os.walk(TEX_ROOT):
    for fn in files:
        key = os.path.basename(fn).lower()
        tex_index.setdefault(key, os.path.join(root, fn))
print('TEX FILES', len(tex_index))

def find_tex(name):
    if not name: return None
    base = os.path.basename(name.replace('\\', '/')).lower()
    return tex_index.get(base)

def load_image(name):
    path = find_tex(name)
    if not path: return None
    key = os.path.basename(path).lower()
    img = bpy.data.images.get(os.path.basename(path))
    if img is None:
        img = bpy.data.images.load(path, check_existing=True)
    return img

# --- parse PMX ---
m = pmx_parser.parse(PMX)
print('PMX', m['name'], 'verts', len(m['vertices']), 'faces', len(m['faces']),
      'mats', len(m['materials']), 'tex', len(m['textures']), 'bones', len(m['bones']))

# --- open style blend, strip Faelynn geometry ---
bpy.ops.wm.open_mainfile(filepath=BASE_BLEND)
pbr_group = None
norm_group = None
for ng in bpy.data.node_groups:
    if ng.name == '着色器_通用PBR': pbr_group = ng
    if ng.name == '计算_切向法线贴图补全': norm_group = ng
print('STYLE GROUPS', pbr_group.name if pbr_group else None, norm_group.name if norm_group else None)

removed = 0
for obj in list(bpy.data.objects):
    if obj.type in ('MESH', 'ARMATURE'):
        bpy.data.objects.remove(obj, do_unlink=True)
        removed += 1
# remove old materials and packed images to keep output lean
for mat in list(bpy.data.materials):
    if mat.users == 0: bpy.data.materials.remove(mat)
for img in list(bpy.data.images):
    if img.users == 0: bpy.data.images.remove(img)
print('removed', removed, 'Faelynn mesh/armature objects')

# --- materials with Faelynn PBR style ---
def tex_name_for_slot(idx):
    if 0 <= idx < len(m['textures']):
        return m['textures'][idx]['path']
    return ''

def companion_tex(base_name, suffix_keys, exts=('.png', '.tga')):
    if not base_name: return None
    base = os.path.basename(base_name.replace('\\', '/')).lower()
    stem = os.path.splitext(base)[0]
    # try common naming: <stem>_n / <stem>_rmo / body_n etc.
    for k in tex_index:
        ks = os.path.splitext(k)[0]
        if any(ks.startswith(stem + s) or ks == stem + s for s in suffix_keys):
            return tex_index[k]
    # trim trailing _d/_da
    for suf in ('_da', '_d', '_a'):
        if stem.endswith(suf):
            st2 = stem[:-len(suf)]
            for k in tex_index:
                ks = os.path.splitext(k)[0]
                if any(ks.startswith(st2 + s) or ks == st2 + s for s in suffix_keys):
                    return tex_index[k]
    return None

mat_objs = []
for i, mm in enumerate(m['materials']):
    name = mm['name_en'] or mm['name']
    mat = bpy.data.materials.new(name='Mishty_%02d_%s' % (i, name))
    mat.use_nodes = True
    mat.surface_render_method = 'DITHERED'
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (700, 0)
    base_path = tex_name_for_slot(mm['tex_idx'])
    base_img = load_image(base_path)
    if pbr_group:
        pbr = nt.nodes.new('ShaderNodeGroup'); pbr.node_tree = pbr_group; pbr.location = (380, 0)
        pbr.label = '基础PBR_头发'
        nt.links.new(pbr.outputs.get('Shader') or pbr.outputs[0], out.inputs['Surface'])
        # sensible defaults from Faelynn shader
        for key, val in [('直接镜面反射ramp混合', 0.35), ('反射强度增强', 1.0), ('GI AO距离', 0.1)]:
            if key in pbr.inputs: pbr.inputs[key].default_value = val
    else:
        pbr = nt.nodes.new('ShaderNodeBsdfPrincipled'); pbr.location = (380, 0)
        nt.links.new(pbr.outputs['BSDF'], out.inputs['Surface'])

    # base color
    if base_img:
        tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = base_img; tex.location = (-600, 200)
        tex.label = 'mmd_base_tex'
        base_img.colorspace_settings.name = 'sRGB'
        nt.links.new(tex.outputs['Color'], pbr.inputs['Base Color'])
        if 'alpha' in pbr.inputs:
            nt.links.new(tex.outputs['Alpha'], pbr.inputs['alpha'])
    else:
        pbr.inputs['Base Color'].default_value = tuple(mm['diffuse'])

    # companion normal & RMO textures from the RAR's normalmap folder
    npath = companion_tex(base_path, ['_n', '_normal'])
    if npath:
        nimg = load_image(npath)
        nimg.colorspace_settings.name = 'Non-Color'
        ntex = nt.nodes.new('ShaderNodeTexImage'); ntex.image = nimg; ntex.location = (-600, -100)
        if norm_group:
            nc = nt.nodes.new('ShaderNodeGroup'); nc.node_tree = norm_group; nc.location = (-250, -100)
            nt.links.new(ntex.outputs['Color'], nc.inputs['Color'])
            nt.links.new(ntex.outputs['Alpha'], nc.inputs['alpha'])
            nt.links.new(nc.outputs['Normal'], pbr.inputs['Normal'])
        else:
            nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-250, -100)
            nt.links.new(ntex.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], pbr.inputs['Normal'])

    rpath = companion_tex(base_path, ['_rmo', '_rmo_'])
    if rpath:
        rimg = load_image(rpath)
        rimg.colorspace_settings.name = 'Non-Color'
        rtex = nt.nodes.new('ShaderNodeTexImage'); rtex.image = rimg; rtex.location = (-600, -400)
        sep = nt.nodes.new('ShaderNodeSeparateColor'); sep.location = (-250, -400)
        nt.links.new(rtex.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Red'], pbr.inputs['Roughness'])
        nt.links.new(sep.outputs['Green'], pbr.inputs['Metallic'])
        nt.links.new(sep.outputs['Blue'], pbr.inputs['AO'])

    mat_objs.append(mat)

# --- mesh ---
verts = [to_bl(v['pos']) for v in m['vertices']]
faces = m['faces']
mesh = bpy.data.meshes.new('Mishty_Mesh')
mesh.from_pydata(verts, [], faces)
mesh.update()
mesh.flip_normals()  # mirror across one axis reverses winding
for mat in mat_objs:
    mesh.materials.append(mat)

# UV layers: primary + additional channels
uv0 = mesh.uv_layers.new(name='UVMap')
uv1 = mesh.uv_layers.new(name='UVMap.1') if len(m['vertices'][0]['auv']) >= 1 else None
uv2 = mesh.uv_layers.new(name='UVMap.2') if len(m['vertices'][0]['auv']) >= 2 else None
for poly in mesh.polygons:
    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index
        v = m['vertices'][vi]
        uv0.data[li].uv = v['uv']
        if uv1: uv1.data[li].uv = v['auv'][0]
        if uv2: uv2.data[li].uv = v['auv'][1]

# per-material face counts (PMX surface_count = vertex index count = 3 * tris)
cum = 0
for i, mm in enumerate(m['materials']):
    tris = mm['surface_count'] // 3
    for fi in range(cum, min(cum + tris, len(mesh.polygons))):
        mesh.polygons[fi].material_index = i
    cum += tris
print('assigned material faces', cum, 'of', len(mesh.polygons))
for p in mesh.polygons: p.use_smooth = True

obj = bpy.data.objects.new('Mishty_Body', mesh)
bpy.context.collection.objects.link(obj)

# --- MMD vertex groups & weights ---
with open(MMD_BONES, encoding='utf-8') as f:
    mmd_bones = json.load(f)
bone_names = [b['name'] for b in mmd_bones]
for bn in bone_names:
    obj.vertex_groups.new(name=bn)
for vi, v in enumerate(m['vertices']):
    w = v['w']
    bs, ws = w['bones'], w['weights']
    for bidx, wt in zip(bs, ws):
        if wt > 1e-5 and 0 <= bidx < len(bone_names):
            obj.vertex_groups[bidx].add([vi], wt, 'REPLACE')
print('vertex groups', len(obj.vertex_groups))

# --- MMD reference armature ---
with open(MMD_BONES, encoding='utf-8') as f:
    mmd_bones = json.load(f)
arm_data = bpy.data.armatures.new('Mishty_MMD_Armature')
arm_obj = bpy.data.objects.new('Mishty_MMD_Arm', arm_data)
bpy.context.collection.objects.link(arm_obj)
bpy.context.view_layer.objects.active = arm_obj
bpy.ops.object.mode_set(mode='EDIT')
heads = [to_bl(b['pos']) for b in mmd_bones]
ebones = arm_data.edit_bones
for i, b in enumerate(mmd_bones):
    eb = ebones.new(b['name'])
    eb.head = heads[i]
    # tail: next child's head if exists, else along +Z 0.05
    kids = [j for j, bb in enumerate(mmd_bones) if bb['parent'] == i]
    if kids:
        eb.tail = heads[kids[0]]
    elif isinstance(b['tail'], (list, tuple)) and len(b['tail']) == 3:
        t = to_bl(b['tail'])
        if math.dist(t, heads[i]) > 1e-4: eb.tail = t
        else: eb.tail = (heads[i][0], heads[i][1], heads[i][2] + 0.04)
    else:
        eb.tail = (heads[i][0], heads[i][1], heads[i][2] + 0.04)
for i, b in enumerate(mmd_bones):
    if 0 <= b['parent'] < len(mmd_bones):
        ebones[b['name']].parent = ebones[mmd_bones[b['parent']]['name']]
        ebones[b['name']].use_connect = False
bpy.ops.object.mode_set(mode='OBJECT')
mod = obj.modifiers.new('MMD_Armature', 'ARMATURE')
mod.object = arm_obj

# --- frame camera to Mishty ---
sc = bpy.context.scene
for cam in [o for o in bpy.data.objects if o.type == 'CAMERA']:
    cam.location = (0.0, -3.2, 1.1)
    cam.rotation_euler = (math.radians(86), 0.0, 0.0)
    cam.data.lens = 55.0
    break

os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print('SAVED', OUT_BLEND, 'size', os.path.getsize(OUT_BLEND))
