"""Restore non-player/NPC-shared resources accidentally hidden by Round-1 keyword scan."""
import os, struct, glob, sys

import ast
SRC = r'D:\workplace2\DL2\work\hide_stock_forearms.py'
tree = ast.parse(open(SRC, encoding='utf-8').read())
class _Cfg: pass
H = _Cfg()
for node in tree.body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        try:
            setattr(H, node.targets[0].id, ast.literal_eval(node.value))
        except Exception:
            pass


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
    return dt, ph, lg, [name(ni[i]) for i in range(nc)]


def part_off(dt, ph, pi):
    pb, po, ps, pcs, pref = ph[pi]
    sec = pb & 0xFF
    return dt[sec][0] & 0xFF, dt[sec][1] * 16 + po * 16, ps


with open(H.STOCK, 'rb') as sf:
    sdt, sph, slg, snames = read_header(sf)
allowed = set(H.TARGETS) | set(H.EXTRA_TARGETS)
for n in snames:
    if n and n.startswith('player_') and any(k in n.lower() for k in H.BRACER_KEYS):
        allowed.add(n)
print('allowed hide count', len(allowed))

restore = []
for bp in sorted(glob.glob(os.path.join(H.BACKUP_DIR, '*.0xF0.stock.bin'))):
    n = os.path.basename(bp)[:-len('.0xF0.stock.bin')]
    if n not in allowed:
        restore.append((n, bp))
print('NPC/shared resources to restore', len(restore))

for pack in [H.PACK, r'E:\SteamLibrary\steamapps\common\Dying Light 2\ph\work\data_platform\pc\assets\common_meshes_pc.rpack']:
    with open(pack, 'r+b') as f:
        dt, ph, lg, names = read_header(f)
        done = 0
        for n, bp in restore:
            idx = [i for i, x in enumerate(names) if x == n]
            if len(idx) != 1:
                print('  MISS', n, idx)
                continue
            bf, fn, fr = lg[idx[0]]
            for k in range(bf & 0xFF):
                pt, off, ps = part_off(dt, ph, fr + k)
                if pt != 0xF0:
                    continue
                data = open(bp, 'rb').read()
                if len(data) != ps:
                    print('  SIZE MISMATCH', n, len(data), ps)
                    break
                f.seek(off)
                f.write(data)
                done += 1
                break
        f.flush()
    print('RESTORED', done, 'in', pack)
