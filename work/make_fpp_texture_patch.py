"""Build patch_manifest_fpp.json: give the injected FPP forearms Mishty's atlas.

player_hands_fpp_a_dif/nrm share the exact IMGC layout (2048x1024 BC1/BC5_SNORM,
12 mips) with player_default_torso_tpp_dif/nrm, so the Round-4 Mishty atlas
payloads can be written verbatim. FPP UV0 comes straight from Mishty's mesh,
so the atlas UVs line up. AO uses the 1024x512 BC4 ocl payload, and det is zeroed
to disable Aiden's skin detail mask. man_bdt_torso_i_grf.png (Fresnel gradient)
is deliberately NOT touched.
"""
import os, json

WORK = r'D:\workplace2\DL2\work'
ATLAS = os.path.join(WORK, 'dl2_assets', 'atlas')
BK = os.path.join(ATLAS, 'original_parts')

zero_det = os.path.join(ATLAS, 'r4_player_hands_fpp_a_det.png.bgra')
with open(zero_det, 'wb') as o:
    o.write(bytes(512 * 256 * 4))

items = [
    ('player_hands_fpp_a_dif.png', 'r4_player_default_torso_tpp_dif.png.bgra', 2048, 1024, 1398144),
    ('player_hands_fpp_a_nrm.png', 'r4_player_default_torso_tpp_nrm.png.bgra', 2048, 1024, 2796240),
    ('player_hands_fpp_a_rgh.png', 'r4_player_default_torso_tpp_ocl.png.bgra', 1024, 512, 349568),
    ('player_hands_fpp_a_det.png', 'r4_player_hands_fpp_a_det.png.bgra', 512, 256, 87424),
]
patches = []
for name, raw, w, h, exp in items:
    src = os.path.join(ATLAS, raw)
    assert os.path.getsize(src) == w * h * 4, (name, os.path.getsize(src))
    patches.append({'name': name, 'raw': src, 'w': w, 'h': h, 'expected_bmp_size': exp})

mpath = os.path.join(ATLAS, 'patch_manifest_fpp.json')
with open(mpath, 'w', encoding='utf-8') as o:
    json.dump({'dry_run': False, 'backup_dir': BK, 'patches': patches,
               'notes': 'FPP Mishty hand atlas: 4 payloads, exact stock lengths; '
                        'Fresnel grf untouched. Stock backups auto-covered by restore_textures.py.'},
              o, ensure_ascii=False, indent=1)
print('WROTE', mpath, len(patches), 'patches')
