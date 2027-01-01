"""Simulate DL2's UV+atlas sampling in Blender by loading the rebuilt interchange mesh."""
import os, struct, math, bpy
from mathutils import Vector

WORK = r'D:\workplace2\DL2\work'
INTER = os.path.join(WORK, 'dl2_assets', 'mishty_dl2_interchange.bin')
ATLAS = os.path.join(WORK, 'dl2_assets', 'atlas')
OUT_DIR = os.path.join(WORK, 'output', 'previews')
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x = 900
sc.render.resolution_y = 1200
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'

# simple studio lighting
world = bpy.data.worlds.new('World')
sc.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.24, 0.27, 0.34, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9

for name, loc, energy in [('Key', (2.5, -3.0, 3.5), 900), ('Fill', (-3.0, -2.0, 1.8), 450), ('Rim', (0.5, 3.0, 2.8), 600)]:
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.size = 2.5
    lo = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector((0, 0, 0.95)) - lo.location).to_track_quat('-Z', 'Y').to_euler()

cam_data = bpy.data.cameras.new('Cam')
cam = bpy.data.objects.new('Cam', cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
cam_data.lens = 55.0

materials = []
for s in range(4):
    mat = bpy.data.materials.new(f'AtlasSlot{s}')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Roughness'].default_value = 0.55
    tex = nt.nodes.new('ShaderNodeTexImage')
    img = bpy.data.images.load(os.path.join(ATLAS, f'slot{s}_dif.png'))
    img.colorspace_settings.name = 'sRGB'
    tex.image = img
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    materials.append(mat)

with open(INTER, 'rb') as f:
    nsub = struct.unpack('<i', f.read(4))[0]
    for s in range(nsub):
        nv, nf = struct.unpack('<2i', f.read(8))
        pos = struct.unpack('<%df' % (nv * 3), f.read(nv * 12))
        nrm = struct.unpack('<%df' % (nv * 3), f.read(nv * 12))
        uv = struct.unpack('<%df' % (nv * 2), f.read(nv * 8))
        bones = f.read(nv * 16)
        weights = f.read(nv * 16)
        faces = struct.unpack('<%dH' % (nf * 3), f.read(nf * 6))
        verts = [(pos[i * 3], -pos[i * 3 + 2], pos[i * 3 + 1]) for i in range(nv)]
        norms = [(nrm[i * 3], -nrm[i * 3 + 2], nrm[i * 3 + 1]) for i in range(nv)]
        # DL2 UV is DirectX v-down; Blender image sampling is v-up -> flip V
        uvs = [(uv[i * 2], 1.0 - uv[i * 2 + 1]) for i in range(nv)]
        tris = [list(faces[i * 3:i * 3 + 3]) for i in range(nf)]
        me = bpy.data.meshes.new(f'Slot{s}')
        me.from_pydata(verts, [], tris)
        me.update()
        uv_layer = me.uv_layers.new(name='UVMap')
        for li in range(len(me.loops)):
            uv_layer.data[li].uv = uvs[me.loops[li].vertex_index]
        me.normals_split_custom_set([tuple(norms[me.loops[li].vertex_index]) for li in range(len(me.loops))])
        me.materials.append(materials[s])
        ob = bpy.data.objects.new(f'Slot{s}', me)
        sc.collection.objects.link(ob)

target = Vector((0.0, 0.0, 0.95))
views = {'front': (0.0, -3.4, 1.15), 'three_quarter': (2.0, -2.9, 1.25), 'back': (0.0, 3.4, 1.15)}
for name, loc in views.items():
    cam.location = loc
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT_DIR, 'Mishty_atlas_verify_' + name + '.png')
    bpy.ops.render.render(write_still=True)
    print('RENDERED', sc.render.filepath)
