"""Build the DL2 data#.pak that exposes only the Mishty-injected torso mesh."""
import os, json, zipfile, copy

GAME = r'E:\SteamLibrary\steamapps\common\Dying Light 2'
BASE_PAK = os.path.join(GAME, 'ph', 'source', 'data0.pak')
OUT = r'D:\workplace2\DL2\work\output\data2.pak'

def keep_slots(raw, keep):
    d = json.loads(raw.decode('utf-8'))
    for slot in d.get('slots', []):
        if slot.get('name') not in keep:
            slot.setdefault('meshResources', {})['resources'] = []
    return json.dumps(d, ensure_ascii=False, indent=2).encode('utf-8')


def redirect_slot(raw, slot_name, mesh_name, *, filter_materials=True):
    d = json.loads(raw.decode('utf-8'))
    for slot in d.get('slots', []):
        if slot.get('name') == slot_name:
            resources = slot.setdefault('meshResources', {}).setdefault('resources', [])
            resources[:] = [copy.deepcopy(resources[0])] if resources else [{
                'name': mesh_name, 'selected': True, 'layoutId': 4,
                'materialsData': []
            }]
            resources[0]['name'] = mesh_name
            # Only hand/glove resources use the hand material whitelist.
            # The injected TORSO mesh must retain the four torso material
            # bindings; replacing them with a hand material makes the body
            # render with the wrong SDB/texture interpretation.
            if filter_materials:
                allowed = {'player_hands_fpp_a.mat', 'player_hands_hair_fpp.mat'}
                mats = resources[0].get('materialsData', [])
                resources[0]['materialsData'] = [m for m in mats if m.get('name') in allowed]
                if not resources[0]['materialsData']:
                    resources[0]['materialsData'].append({
                        'number': 1, 'name': 'player_hands_fpp_a.mat', 'layoutId': 4, 'loadFlags': 'S'
                    })
    return json.dumps(d, ensure_ascii=False, indent=2).encode('utf-8')

with zipfile.ZipFile(BASE_PAK) as z:
    tpp = z.read('models/player/player_tpp_skeleton.model')
    fpp = z.read('models/player/player_fpp_skeleton.model')
    pilgrim_tpp = z.read('models/player/player_outfit_pilgrim_a_tpp.model')
    pilgrim_fpp = z.read('models/player/player_outfit_pilgrim_a_fpp.model')

# TPP: only TORSO, pointing at the Mishty-injected player_default_torso_tpp.msh
new_tpp = keep_slots(tpp, {'TORSO'})

# FPP: keep the complete Mishty body in TORSO so the camera can render legs
# during kicks/slides. The injected torso resource contains the model-first body
# and is the only full-body provider; LEGS/LEGS_PART_* stay empty to avoid a
# second stock leg assembly. ARMS/ARMS_PART_1 provide forearms and
# PLAYER_GLOVES provides the hand/finger geometry.
new_fpp = redirect_slot(
    keep_slots(fpp, {'TORSO', 'ARMS', 'ARMS_PART_1', 'PLAYER_GLOVES'}),
    'TORSO', 'player_default_torso_tpp.msh', filter_materials=False)
new_fpp = redirect_slot(
    new_fpp,
    'PLAYER_GLOVES', 'player_hands_fpp_a.msh')
# Default Pilgrim_Hooded appearance falls back to this outfit assembly; override
# it too so hood/belt/biomarker/head parts do not layer over Mishty, and point
# its PLAYER_GLOVES at the Mishty-injected player_hands_fpp_a.msh.
new_pilgrim_tpp = keep_slots(pilgrim_tpp, {'TORSO'})
new_pilgrim_fpp = redirect_slot(
    keep_slots(pilgrim_fpp, {'TORSO', 'ARMS', 'ARMS_PART_1', 'PLAYER_GLOVES'}),
    'TORSO', 'player_default_torso_tpp.msh', filter_materials=False)
new_pilgrim_fpp = redirect_slot(
    new_pilgrim_fpp,
    'PLAYER_GLOVES', 'player_hands_fpp_a.msh')

readme = (
    "Mishty for Dying Light 2 (Mesh injection build)\n"
    "Requires common_meshes_pc_mishty.rpack installed at:\n"
    "  ph\\work\\data_platform\\pc\\assets\\common_meshes_pc.rpack\n"
    "Back up the original rpack before installing. See README_安装与后续步骤.txt.\n"
).encode('utf-8')

with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('models/player/player_tpp_skeleton.model', new_tpp)
    z.writestr('models/player/player_fpp_skeleton.model', new_fpp)

    # Equipment isolation: every player outfit model must use the Mishty body,
    # not the mesh selected by an equipped armor/clothing item. We keep the
    # player's functional FPP arm/hand slots, but clear all outfit-specific
    # head, torso overlays, legs, gloves, belts, backpacks and accessories.
    # This changes only player outfit assembly models; item icons/stats and
    # weapon resources are not touched.
    with zipfile.ZipFile(BASE_PAK) as base:
        outfit_paths = sorted(
            n for n in base.namelist()
            if n.startswith('models/player/') and n.endswith('.model')
            and '/player_outfit_' in n
        )
        for path in outfit_paths:
            raw = base.read(path)
            if path.endswith('_fpp.model'):
                patched = redirect_slot(
                    keep_slots(raw, {'TORSO', 'ARMS', 'ARMS_PART_1', 'PLAYER_GLOVES'}),
                    'TORSO', 'player_default_torso_tpp.msh', filter_materials=False)
                patched = redirect_slot(patched, 'PLAYER_GLOVES', 'player_hands_fpp_a.msh')
            else:
                patched = redirect_slot(
                    keep_slots(raw, {'TORSO'}),
                    'TORSO', 'player_default_torso_tpp.msh', filter_materials=False)
            z.writestr(path, patched)

    z.writestr('Mishty_README.txt', readme)

print('WROTE', OUT, os.path.getsize(OUT))
with zipfile.ZipFile(OUT) as z:
    for n in z.namelist():
        d = json.loads(z.read(n)) if n.endswith('.model') else None
        if d:
            active = [(s['name'], [r['name'] for r in s['meshResources']['resources']])
                      for s in d['slots'] if s['meshResources']['resources']]
            print(' ', n, 'active slots:', active)
