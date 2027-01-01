"""Bake Mishty's 42 PMX materials into 4 DL2 material-slot atlases and rewrite UV0.

DL2's player_default_torso_tpp.msh has 4 material slots bound to fixed SDB textures.
This script partitions the 42 PMX materials across those 4 slots, packs each group's
diffuse / normal / RMO textures into the exact resolution of the corresponding stock
DL2 texture, and emits a new mishty_dl2_interchange.bin with atlas UVs.
"""
import os, sys, json, struct, math
from collections import defaultdict
from PIL import Image, ImageOps

WORK = r'D:\workplace2\DL2\work'
TEX_ROOT = os.path.join(WORK, 'Mishty_米什缇01皮肤')
RAW_BIN = os.path.join(WORK, 'dl2_assets', 'mishty_raw.bin')
META = os.path.join(WORK, 'dl2_assets', 'mishty_raw_meta.json')
OUT_DIR = os.path.join(WORK, 'dl2_assets', 'atlas')
INTER = os.path.join(WORK, 'dl2_assets', 'mishty_dl2_interchange.bin')
os.makedirs(OUT_DIR, exist_ok=True)

# DL2 slot -> (atlas W,H for dif/nrm, ocl/rgh size, stock texture names)
SLOTS = [
    {'slot': 0, 'w': 2048, 'h': 1024, 'dif': 'player_default_torso_tpp_dif.png',
     'nrm': 'player_default_torso_tpp_nrm.png', 'ocl': 'player_default_torso_tpp_ocl.png',
     'ocl_size': (1024, 512), 'rgh': 'player_default_torso_tpp_rgh.png',
     'rgh_size': (512, 256), 'det': 'player_default_torso_tpp_det.png',
     'det_size': (512, 256)},
    {'slot': 1, 'w': 128, 'h': 128, 'dif': 'player_default_torso_detail_tpp_dif.png',
     'nrm': 'player_default_torso_detail_tpp_nrm.png',
     'nrm_size': (256, 256), 'clp': 'player_default_torso_detail_tpp_clp.png',
     'clp_size': (256, 256)},
    {'slot': 2, 'w': 32, 'h': 32, 'dif': 'zipper_a_dif.png',
     'nrm': 'zipper_a_nrm.png', 'nrm_size': (64, 64),
     'ocl': 'zipper_a_ocl.png', 'ocl_size': (32, 32),
     'clp': 'zipper_a_clp.png', 'clp_size': (32, 32)},
    {'slot': 3, 'w': 512, 'h': 512, 'dif': 'player_default_torso_sleeves_tpp_dif.png',
     'nrm': 'player_default_torso_sleeves_tpp_nrm.png',
     'ocl': 'player_default_torso_sleeves_tpp_ocl.png', 'ocl_size': (256, 256),
     'rgh': 'player_default_torso_sleeves_tpp_rgh.png', 'rgh_size': (256, 256),
     'det': 'player_default_torso_sleeves_tpp_det.png', 'det_size': (256, 256)},
]

# --- index source textures ---
tex_index = {}
for root, dirs, files in os.walk(TEX_ROOT):
    for fn in files:
        tex_index.setdefault(os.path.basename(fn).lower(), os.path.join(root, fn))

def find_tex(name):
    if not name:
        return None
    return tex_index.get(os.path.basename(name.replace('\\', '/')).lower())

def companion_tex(base_name, suffixes):
    if not base_name:
        return None
    base = os.path.basename(base_name.replace('\\', '/')).lower()
    stem = os.path.splitext(base)[0]
    for k in tex_index:
        ks = os.path.splitext(k)[0]
        if any(ks == stem + s or ks.startswith(stem + s) for s in suffixes):
            return tex_index[k]
    for suf in ('_da', '_d', '_a'):
        if stem.endswith(suf):
            st2 = stem[:-len(suf)]
            for k in tex_index:
                ks = os.path.splitext(k)[0]
                if any(ks == st2 + s or ks.startswith(st2 + s) for s in suffixes):
                    return tex_index[k]
    return None

img_cache = {}
def load(path):
    if path is None:
        return None
    if path not in img_cache:
        try:
            img_cache[path] = Image.open(path).convert('RGBA')
        except Exception as e:
            print('  WARN image', path, e)
            img_cache[path] = None
    return img_cache[path]

# --- read raw mesh ---
meta = json.load(open(META, encoding='utf-8'))
mats = meta['materials']
tex_paths = meta['textures']
with open(RAW_BIN, 'rb') as f:
    nv, nf = struct.unpack('<2i', f.read(8))
    verts = []
    for i in range(nv):
        pos = struct.unpack('<3f', f.read(12))
        nrm = struct.unpack('<3f', f.read(12))
        bones = struct.unpack('<4i', f.read(16))
        weights = struct.unpack('<4f', f.read(16))
        verts.append((pos, nrm, bones, weights))
    faces = []
    for i in range(nf):
        mi = struct.unpack_from('<h', f.read(2))[0]
        corners = [struct.unpack('<i2f', f.read(12)) for _ in range(3)]
        faces.append((mi, corners))
print('loaded', nv, 'verts', nf, 'faces', len(mats), 'materials')

# --- UV bbox per material (robust to tiled outlier UVs) ---
bb = {}
face_cnt = defaultdict(int)
for mi, corners in faces:
    face_cnt[mi] += 1
    b = bb.setdefault(mi, [1e9, -1e9, 1e9, -1e9])
    for vi, u, v in corners:
        b[0] = min(b[0], u); b[1] = max(b[1], u)
        b[2] = min(b[2], v); b[3] = max(b[3], v)
for mi, b in bb.items():
    b[0] = max(-0.01, b[0]); b[1] = min(1.01, b[1])
    b[2] = max(-0.01, b[2]); b[3] = min(1.01, b[3])

# --- assign materials to the 4 slots by triangle count ---
order = sorted(bb.keys(), key=lambda m: face_cnt[m])
mat_slot = {}
mat_slot[order[0]] = 2; mat_slot[order[1]] = 2      # 32x32
mat_slot[order[2]] = 1; mat_slot[order[3]] = 1      # 128x128
for m in order[4:12]:
    mat_slot[m] = 3                                  # 512x512
for m in order[12:]:
    mat_slot[m] = 0                                  # 2048x1024
for s in range(4):
    ms = [m for m in range(len(mats)) if mat_slot.get(m) == s]
    print(f'slot {s}: {len(ms)} materials, {sum(face_cnt[m] for m in ms)} faces, '
          f'names={[mats[m]["name"][:22] for m in ms[:6]]}')

# --- shelf pack with uniform scale per slot ---
def pack(items, W, H, gutter=4):
    """items: list of (key, req_w, req_h). Returns (scale, rects)."""
    # binary search largest scale that fits
    def attempt(scale):
        rw = sorted(((k, max(8, int(math.ceil(rw * scale))), max(8, int(math.ceil(rh * scale))))
                     for k, rw, rh in items), key=lambda x: -x[2])
        x = gutter; y = gutter; shelf_h = 0
        rects = {}
        for k, w, h in rw:
            if w + 2 * gutter > W or h + 2 * gutter > H:
                return None
            if x + w + gutter > W:
                y += shelf_h + gutter
                x = gutter; shelf_h = 0
            if y + h + gutter > H:
                return None
            rects[k] = (x, y, w, h)
            x += w + gutter
            shelf_h = max(shelf_h, h)
        return rects
    lo, hi = 0.01, 2.0
    best = (0.01, None)
    for _ in range(28):
        mid = (lo + hi) / 2
        r = attempt(mid)
        if r is not None:
            best = (mid, r); lo = mid
        else:
            hi = mid
    return best

GUTTER = 4
slot_rects = {}
for s, cfg in enumerate(SLOTS):
    W, H = cfg['w'], cfg['h']
    ms = [m for m in range(len(mats)) if mat_slot.get(m) == s]
    reqs = []
    for m in ms:
        base = find_tex(tex_paths[mats[m]['tex_idx']]) if mats[m]['tex_idx'] < len(tex_paths) else None
        im = load(base)
        sw, sh = im.size if im else (512, 512)
        b = bb[m]
        du, dv = max(0.01, b[1] - b[0]), max(0.01, b[3] - b[2])
        # weight by UV-covered source pixels and mesh prominence
        reqs.append((m, du * sw, dv * sh))
    scale, rects = pack(reqs, W, H, GUTTER)
    slot_rects[s] = rects
    print(f'pack slot {s}: scale={scale:.4f} tiles={len(rects)} '
          f'example={list(rects.items())[:3]}')

# --- bake atlases ---
def crop_flip(im, b):
    """Crop PMX UV bbox (OpenGL v-up) and flip vertically for DL2 DirectX v-down UVs."""
    w, h = im.size
    left = max(0, int(math.floor(b[0] * w)))
    right = min(w, max(left + 1, int(math.ceil(b[1] * w))))
    top = max(0, int(math.floor((1.0 - b[3]) * h)))
    bottom = min(h, max(top + 1, int(math.ceil((1.0 - b[2]) * h))))
    return ImageOps.flip(im.crop((left, top, right, bottom)))

for s, cfg in enumerate(SLOTS):
    W, H = cfg['w'], cfg['h']
    dif = Image.new('RGBA', (W, H), (195, 199, 202, 255))
    nrm = Image.new('RGBA', (W, H), (128, 128, 255, 255))
    rgh = Image.new('RGBA', (W, H), (150, 150, 150, 255))
    ocl = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    rects = slot_rects[s]
    for m, (x, y, tw, th) in rects.items():
        mm = mats[m]
        base = find_tex(tex_paths[mm['tex_idx']]) if mm['tex_idx'] < len(tex_paths) else None
        b = bb[m]
        im = load(base)
        if im:
            tile = crop_flip(im, b).resize((tw, th), Image.Resampling.LANCZOS)
            dcol = mm['diffuse']
            # apply MMD material tint
            if any(abs(c - 1.0) > 1e-3 for c in dcol[:3]):
                r, g, bl, a = tile.split()
                r = r.point(lambda v: min(255, int(v * dcol[0])))
                g = g.point(lambda v: min(255, int(v * dcol[1])))
                bl = bl.point(lambda v: min(255, int(v * dcol[2])))
                tile = Image.merge('RGBA', (r, g, bl, a))
            # Keep diffuse fully opaque: BC1 1-bit alpha turns every transparent
            # 4x4 block black, which produces checkerboard artifacts on thin hair
            # and cloth at higher mip levels.
            r, g, bl, a = tile.split()
            dif.paste(Image.merge('RGBA', (r, g, bl, Image.new('L', (tw, th), 255))), (x, y))
        else:
            col = tuple(max(0, min(255, int(c * 255))) for c in mm['diffuse'][:3]) + (255,)
            dif.paste(Image.new('RGBA', (tw, th), col), (x, y))
        # normal
        npath = companion_tex(base, ['_n', '_normal'])
        nim = load(npath)
        if nim:
            ntile = crop_flip(nim, b).resize((tw, th), Image.Resampling.LANCZOS)
            nrm.paste(ntile, (x, y))
        # roughness / AO from RMO if present
        rpath = companion_tex(base, ['_rmo'])
        rim = load(rpath)
        if rim:
            rmo = crop_flip(rim, b).resize((tw, th), Image.Resampling.BILINEAR)
            rr, gg, bb2, aa = rmo.split()
            rgh.paste(Image.merge('RGBA', (rr, rr, rr, Image.new('L', (tw, th), 255))), (x, y))
            ocl.paste(Image.merge('RGBA', (bb2, bb2, bb2, Image.new('L', (tw, th), 255))), (x, y))
        else:
            rgh.paste(Image.new('RGBA', (tw, th), (150, 150, 150, 255)), (x, y))

    # Extend every tile's border pixels into the gutter so mipmaps never sample
    # background/adjacent-tile colors at UV edges (eliminates dark speckles/checker).
    for x, y, tw, th in rects.values():
        for atlas in (dif, nrm, rgh, ocl):
            tile = atlas.crop((x, y, x + tw, y + th))
            g = GUTTER
            atlas.paste(tile.crop((0, 0, 1, th)).resize((g, th)), (x - g, y))
            atlas.paste(tile.crop((tw - 1, 0, tw, th)).resize((g, th)), (x + tw, y))
            atlas.paste(tile.crop((0, 0, tw, 1)).resize((tw, g)), (x, y - g))
            atlas.paste(tile.crop((0, th - 1, tw, th)).resize((tw, g)), (x, y + th))
            atlas.paste(tile.getpixel((0, 0)), (x - g, y - g, x, y))
            atlas.paste(tile.getpixel((tw - 1, 0)), (x + tw, y - g, x + tw + g, y))
            atlas.paste(tile.getpixel((0, th - 1)), (x - g, y + th, x, y + th + g))
            atlas.paste(tile.getpixel((tw - 1, th - 1)), (x + tw, y + th, x + tw + g, y + th + g))
    dif.save(os.path.join(OUT_DIR, f'slot{s}_dif.png'))
    nrm.save(os.path.join(OUT_DIR, f'slot{s}_nrm.png'))
    rgh.save(os.path.join(OUT_DIR, f'slot{s}_rgh.png'))
    ocl.save(os.path.join(OUT_DIR, f'slot{s}_ocl.png'))
    print(f'baked slot {s}: {W}x{H}')

# --- emit remapped interchange.bin ---
def remap_uv(m, u, v):
    s = mat_slot[m]
    x, y, tw, th = slot_rects[s][m]
    b = bb[m]
    du, dv = max(1e-5, b[1] - b[0]), max(1e-5, b[3] - b[2])
    fu = max(0.0, min(1.0, (u - b[0]) / du))
    fv = max(0.0, min(1.0, (v - b[2]) / dv))
    cfg = SLOTS[s]
    return ((x + 0.5 + fu * (tw - 1)) / cfg['w'],
            (y + 0.5 + fv * (th - 1)) / cfg['h'])

submeshes = [{'verts': [], 'faces': [], 'vmap': {}} for _ in range(4)]
for mi, corners in faces:
    s = mat_slot[mi]
    sm = submeshes[s]
    tri = []
    for vi, u, v in corners:
        uv = remap_uv(mi, u, v)
        key = (vi, uv)
        if key not in sm['vmap']:
            sm['vmap'][key] = len(sm['verts'])
            sm['verts'].append((vi, uv))
        tri.append(sm['vmap'][key])
    if len(tri) >= 3:
        sm['faces'].append(tuple(tri[:3]))

counts = [len(s['verts']) for s in submeshes]
print('submesh verts', counts, 'total', sum(counts), 'faces', [len(s['faces']) for s in submeshes])
if sum(counts) > 65535:
    raise RuntimeError('total verts %d exceeds 65535 u16 index window' % sum(counts))

with open(INTER, 'wb') as f:
    f.write(struct.pack('<i', 4))
    for sm in submeshes:
        nv_s, nf_s = len(sm['verts']), len(sm['faces'])
        f.write(struct.pack('<2i', nv_s, nf_s))
        for vi, uv in sm['verts']:
            pos, nrm, bones, weights = verts[vi]
            f.write(struct.pack('<3f', *pos))
        for vi, uv in sm['verts']:
            pos, nrm, bones, weights = verts[vi]
            f.write(struct.pack('<3f', *nrm))
        for vi, uv in sm['verts']:
            f.write(struct.pack('<2f', *uv))
        for vi, uv in sm['verts']:
            pos, nrm, bones, weights = verts[vi]
            f.write(struct.pack('<4i', *bones))
        for vi, uv in sm['verts']:
            pos, nrm, bones, weights = verts[vi]
            f.write(struct.pack('<4f', *weights))
        for tri in sm['faces']:
            f.write(struct.pack('<3H', *tri))
print('WROTE', INTER, os.path.getsize(INTER))

# --- prepare BGRA payloads and patch manifest ---
patches = []
backup_dir = os.path.join(OUT_DIR, 'original_parts')
def add_patch(name, pil_img, size=None, single_channel=False):
    if size and pil_img.size != size:
        pil_img = pil_img.resize(size, Image.Resampling.LANCZOS)
    im = pil_img.convert('RGBA')
    if single_channel:
        r, g, b, a = im.split()
        im = Image.merge('RGBA', (r, r, r, Image.new('L', im.size, 255)))
    raw = os.path.join(OUT_DIR, name.replace('/', '_') + '.bgra')
    with open(raw, 'wb') as o:
        o.write(im.tobytes('raw', 'BGRA'))
    patches.append({'name': name, 'raw': raw, 'w': im.width, 'h': im.height})

# Neutralize Aiden's separate wool/fabric detail layer so its stitch/chevron
# pattern never overlays Mishty's skin regardless of detail-mask polarity.
add_patch('player_default_torso_detail_tpp_dif.png',
          Image.new('RGBA', (128, 128), (255, 255, 255, 255)))
add_patch('player_default_torso_detail_tpp_nrm.png',
          Image.new('RGBA', (256, 256), (128, 128, 255, 255)))

for s, cfg in enumerate(SLOTS):
    add_patch(cfg['dif'], Image.open(os.path.join(OUT_DIR, f'slot{s}_dif.png')))
    nrm_size = cfg.get('nrm_size', (cfg['w'], cfg['h']))
    add_patch(cfg['nrm'], Image.open(os.path.join(OUT_DIR, f'slot{s}_nrm.png')), nrm_size)
    if 'ocl' in cfg:
        add_patch(cfg['ocl'], Image.open(os.path.join(OUT_DIR, f'slot{s}_ocl.png')),
                  cfg.get('ocl_size', (cfg['w'], cfg['h'])), single_channel=True)
    if 'rgh' in cfg:
        add_patch(cfg['rgh'], Image.open(os.path.join(OUT_DIR, f'slot{s}_rgh.png')),
                  cfg.get('rgh_size', (cfg['w'], cfg['h'])), single_channel=True)
    if 'clp' in cfg:
        # neutral clip mask (all 255 -> no cutout)
        add_patch(cfg['clp'], Image.new('RGBA', cfg['clp_size'], (255, 255, 255, 255)),
                  cfg['clp_size'], single_channel=True)
    if 'det' in cfg:
        # disable Aiden's wool detail mask
        add_patch(cfg['det'], Image.new('RGBA', cfg['det_size'], (0, 0, 0, 255)),
                  cfg['det_size'], single_channel=True)

manifest = {'dry_run': False, 'backup_dir': backup_dir, 'patches': patches}
mpath = os.path.join(OUT_DIR, 'patch_manifest.json')
with open(mpath, 'w', encoding='utf-8') as o:
    json.dump(manifest, o, ensure_ascii=False, indent=1)
print('WROTE', mpath, len(patches), 'patches')
