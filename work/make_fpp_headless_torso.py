import bpy, bmesh, json
from pathlib import Path
ROOT=Path(r'D:\workplace2\DL2')
SOURCE=ROOT/'work/output/Mishty_DL2_Adapted.blend'
OUT_BLEND=ROOT/'work/output/model_first/Mishty_fpp_headless_torso_candidate.blend'
OUT_INTER=ROOT/'work/dl2_assets/mishty_fpp_headless_torso_interchange.bin'
HIDE_PREFIXES=('mishty_00_face','mishty_01_mouth','mishty_02_teeth','mishty_03_teeth','mishty_04_tongue','mishty_05_eyelid','mishty_06_eyewhite','mishty_07_brows','mishty_08_lashes','mishty_09_eyes','mishty_10_eyes+','mishty_35_haira','mishty_36_hairb','mishty_38_cth1-hat','mishty_39_cth1-hat','mishty_40_eyeshadow','mishty_41_emotions')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
obj=bpy.data.objects['Mishty_Body']
# Modify only this in-memory copy of the opened source; the stable source file is never saved.
# Remove only head/face/hair/hat material faces; keep neck/body skin and collar.
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
mesh=obj.data
bm=bmesh.new(); bm.from_mesh(mesh)
remove=[]
for f in bm.faces:
    mat=mesh.materials[f.material_index].name.lower() if f.material_index < len(mesh.materials) else ''
    if mat.startswith(HIDE_PREFIXES): remove.append(f)
bmesh.ops.delete(bm, geom=remove, context='FACES')
bm.to_mesh(mesh); bm.free(); mesh.update()
# Remove old body object, keep armature and the filtered duplicate.
for old in list(bpy.data.objects):
    if old.name == 'Mishty_Body.001': bpy.data.objects.remove(old, do_unlink=True)
obj.name='Mishty_Body'
OUT_BLEND.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
# Run existing exporter against this candidate by substituting only its input/output constants.
source=(ROOT/'work/export_mishty_for_dl2.py').read_text(encoding='utf-8')
source=source.replace("IN_BLEND = os.path.join(WORK, 'output', 'Mishty_DL2_Adapted.blend')",f"IN_BLEND = r'{OUT_BLEND}'")
source=source.replace("OUT_BIN = os.path.join(WORK, 'dl2_assets', 'mishty_dl2_interchange.bin')",f"OUT_BIN = r'{OUT_INTER}'")
exec(compile(source,'export_mishty_for_dl2_headless.py','exec'),globals(),globals())
print(json.dumps({'candidate_blend':str(OUT_BLEND),'interchange':str(OUT_INTER),'hidden_material_faces':len(remove)},ensure_ascii=False))
