"""Hide Aiden's stock TPP hands/forearms/gloves by relocating their 0xF0 vertices.

The PLAYER_GLOVES slot loads player_hands_tpp_a.msh even when data2.pak clears
the slot (default outfit fallback), so hiding must happen at the resource level.
Vertex count, indices, skin weights and part lengths stay unchanged so the engine
loads cleanly and handholder weapon attachments remain on the skeleton.
"""
import os, struct

PACK = r'D:\workplace2\DL2\work\output\common_meshes_pc_mishty.rpack'
STOCK = r'E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\common_meshes_pc.rpack.mishty_bak'
BACKUP_DIR = r'D:\workplace2\DL2\work\dl2_assets\atlas\original_parts'
TARGETS = [
    'player_forearm_left_long_tpp',
    'player_forearm_right_long_tpp',
    'player_hands_tpp_a',
    'player_default_gloves_tpp',
    'player_forearm_tpp_a',
    'player_upper_arms_a_tpp',
]
BRACER_KEYS = ('bracer', 'bracelet', 'arm_belt', 'arm_wrapper', 'arm_decal')
# Stock player-only parts that overlap Mishty's full-body mesh.
# All NPC/shared resources (sh_npc_aiden, npc_aiden_hair*, man_*, wmn_*,
# loot_*, frn_*) are intentionally kept intact; data2.pak slot overrides
# prevent Aiden's head/hair from loading on the player without affecting NPCs.
EXTRA_TARGETS = [
    'player_backpack',
    'player_default_torso_hood_a_tpp',
    'player_default_torso_belt_b_tpp',
    'player_default_torso_belt_tpp',
    'player_default_pants_tpp',
    'player_default_shoes_tpp',
    'player_range_headwear_a_tpp',
    'player_biomarker_e3',
    'player_default_gloves_fpp',
    # player_hands_fpp_a + player_forearm_left/right_long_fpp are NOT hidden:
    # they now host Mishty's first-person hands and forearms.
    'player_forearm_fpp_a',
]
STRIDE = 40
HIDE_POS = struct.pack('<3f', 0.0, -1000.0, 0.0)


def read_header(f):
    magic, ver, flags, pc, tc, nc, ns, lc, al = struct.unpack('<4s8I', f.read(36))
    assert magic == b'RP6L'
    dt = [struct.unpack('<5I', f.read(20)) for _ in range(tc)]
    ph = [struct.unpack('<3I2h', f.read(16)) for _ in range(pc)]
    lg = [struct.unpack('<3I', f.read(12)) for _ in range(nc)]
    ni = struct.unpack('<%dI' % nc, f.read(4 * nc))
    nb = f.read(ns)
    def name(off):
        e = nb.find(b'\0', off)
        return nb[off:e].decode('ascii', 'replace')
    names = [name(ni[i]) for i in range(nc)]
    return dt, ph, lg, names


def part_off_size(dt, ph, pi):
    pb, po, ps, pcs, pref = ph[pi]
    sec = pb & 0xFF
    return dt[sec][0] & 0xFF, dt[sec][1] * 16 + po * 16, ps


os.makedirs(BACKUP_DIR, exist_ok=True)
with open(STOCK, 'rb') as sf:
    sdt, sph, slg, snames = read_header(sf)
    all_targets = set(TARGETS) | set(EXTRA_TARGETS)
    for n in snames:
        nl = n.lower()
        if n and n.startswith('player_') and any(k in nl for k in BRACER_KEYS):
            all_targets.add(n)
    print('target resources:', len(all_targets))
    backup = {}
    for target in sorted(all_targets):
        if target not in snames: continue
        sbf, sfn, sfr = slg[snames.index(target)]
        for k in range(sbf & 0xFF):
            pt, off, ps = part_off_size(sdt, sph, sfr + k)
            if pt == 0xF0:
                sf.seek(off)
                bk = os.path.join(BACKUP_DIR, target + '.0xF0.stock.bin')
                if not os.path.exists(bk):
                    with open(bk, 'wb') as o: o.write(sf.read(ps))
                backup[target] = (off, ps)
                break

with open(PACK, 'r+b') as f:
    dt, ph, lg, names = read_header(f)
    count = 0
    for target in sorted(backup):
        hits = [i for i, n in enumerate(names) if n == target]
        if len(hits) != 1: continue
        idx = hits[0]
        bf, first_name, first_res = lg[idx]
        for k in range(bf & 0xFF):
            pi = first_res + k
            pt, off, ps = part_off_size(dt, ph, pi)
            if pt != 0xF0:
                continue
            assert ps % STRIDE == 0, (target, ps)
            f.seek(off)
            data = bytearray(f.read(ps))
            for i in range(0, ps, STRIDE):
                data[i:i+12] = HIDE_POS
            f.seek(off)
            f.write(data)
            count += 1
            if target in TARGETS or 'bracer' in target or 'bracelet' in target:
                print('HIDDEN', target, '0xF0 off', off, 'verts', ps // STRIDE)
            break
    f.flush()
print('DONE hidden', count, 'resources')
