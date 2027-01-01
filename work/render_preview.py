"""Render styled Mishty preview views from the DL2-adapted blend."""
import os, math, bpy
from mathutils import Vector

WORK = r'D:\workplace2\DL2\work'
IN_BLEND = os.path.join(WORK, 'output', 'Mishty_DL2_Adapted.blend')
OUT_DIR = os.path.join(WORK, 'output', 'previews')
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=IN_BLEND)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x = 900
sc.render.resolution_y = 1200
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.film_transparent = False
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'

cam = next(o for o in bpy.data.objects if o.type == 'CAMERA')
sc.camera = cam
target = Vector((0.0, 0.0, 0.95))

views = {
    'front': (0.0, -3.4, 1.15),
    'three_quarter': (2.0, -2.9, 1.25),
    'side': (3.4, 0.0, 1.15),
    'back': (0.0, 3.4, 1.15),
}
for name, loc in views.items():
    cam.location = loc
    direction = target - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 55.0
    sc.render.filepath = os.path.join(OUT_DIR, 'Mishty_%s.png' % name)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', sc.render.filepath)

# Workbench bone/weight-overview render (front, X-ray armature)
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'
sc.display.shading.color_type = 'MATERIAL'
arm = bpy.data.objects.get('DL2_player_armature')
if arm:
    arm.show_in_front = True
    arm.data.display_type = 'STICK'
cam.location = (0.0, -3.4, 1.15)
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.render.filepath = os.path.join(OUT_DIR, 'Mishty_DL2_skeleton.png')
bpy.ops.render.render(write_still=True)
print('RENDERED', sc.render.filepath)
