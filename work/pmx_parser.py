"""Minimal PMX 2.0 parser for geometry, materials, textures and bones."""
import struct, os

class Reader:
    def __init__(self, path, enc='utf-16-le'):
        self.f = open(path, 'rb')
        self.enc = enc
        self.g = [1, 1, 1, 1, 1, 1, 1, 1]
    def raw(self, n): return self.f.read(n)
    def u8(self): return self.raw(1)[0]
    def i8(self): return struct.unpack('<b', self.raw(1))[0]
    def u16(self): return struct.unpack('<H', self.raw(2))[0]
    def i32(self): return struct.unpack('<i', self.raw(4))[0]
    def u32(self): return struct.unpack('<I', self.raw(4))[0]
    def f32(self): return struct.unpack('<f', self.raw(4))[0]
    def vec2(self): return struct.unpack('<2f', self.raw(8))
    def vec3(self): return struct.unpack('<3f', self.raw(12))
    def vec4(self): return struct.unpack('<4f', self.raw(16))
    def idx(self, kind):
        sz = self.g[kind]
        if sz == 1: return self.u8()
        if sz == 2: return self.u16()
        if sz == 4: return self.u32()
        raise ValueError(sz)
    def sidx(self, kind):
        sz = self.g[kind]
        if sz == 1: return self.i8()
        if sz == 2: return struct.unpack('<h', self.raw(2))[0]
        if sz == 4: return self.i32()
        raise ValueError(sz)
    def text(self):
        n = self.i32()
        return self.raw(n).decode(self.enc, 'replace').replace('\x00', '')

def parse(path):
    r = Reader(path)
    hdr = r.raw(17)
    if hdr[:4] != b'PMX ': raise ValueError('not PMX')
    ver = struct.unpack_from('<f', hdr, 4)[0]
    gc = hdr[8]
    r.g = list(hdr[9:9+gc])
    r.enc = 'utf-16-le' if r.g[0] == 0 else 'utf-8'
    model = {'name': r.text(), 'name_en': r.text(), 'comment': r.text(), 'comment_en': r.text(),
             'version': ver, 'additional_uvs': r.g[1]}

    # vertices
    vc = r.i32()
    vertices = []
    for i in range(vc):
        pos = r.vec3(); nrm = r.vec3(); uv = r.vec2()
        # This PMX (GF2 export) stores g[1]+1 additional UV channels
        auv = [r.vec2() for _ in range(r.g[1] + 1)]
        wtype = r.u8()
        w = {'type': wtype}
        if wtype in (0, 1, 2, 3, 4):
            if wtype == 0:
                w['bones'] = [r.idx(5)]; w['weights'] = [1.0]
            elif wtype == 1:
                b1, b2 = r.idx(5), r.idx(5); w1 = r.f32()
                w['bones'] = [b1, b2]; w['weights'] = [w1, 1.0 - w1]
            elif wtype in (2, 4):
                bs = [r.idx(5) for _ in range(4)]
                ws = [r.f32() for _ in range(4)]
                w['bones'] = bs; w['weights'] = ws
            elif wtype == 3:  # SDEF
                bs = [r.idx(5) for _ in range(3)]
                ws = [r.f32() for _ in range(3)]
                w['bones'] = bs; w['weights'] = ws
                w['C'] = r.vec3(); w['R0'] = r.vec3(); w['R1'] = r.vec3()
        else:
            raise ValueError('unknown weight type %d at vertex %d' % (wtype, i))
        r.f32()  # edge scale
        vertices.append({'pos': pos, 'nrm': nrm, 'uv': uv, 'auv': auv, 'w': w})
    model['vertices'] = vertices

    # faces: GF2 PMX stores total vertex-index count (3 * triangle count), then flat u32 indices
    idx_count = r.i32()
    flat = [r.idx(2) for _ in range(idx_count)]
    faces = [flat[i:i+3] for i in range(0, len(flat) - 2, 3)]
    model['faces'] = faces

    # textures: GF2 PMX stores one localized path string per texture
    tc = r.i32()
    textures = []
    for i in range(tc):
        name = r.text()
        textures.append({'name': name, 'path': name})
    model['textures'] = textures

    # materials
    mc = r.i32()
    materials = []
    for i in range(mc):
        m = {'name': r.text(), 'name_en': r.text()}
        m['diffuse'] = r.vec4(); m['specular'] = r.vec3(); m['specular_power'] = r.f32()
        m['ambient'] = r.vec3(); m['draw_flags'] = r.u8(); m['edge_color'] = r.vec4()
        m['edge_size'] = r.f32()
        m['tex_idx'] = r.idx(3); m['sphere_tex_idx'] = r.idx(3); m['sphere_mode'] = r.u8()
        m['toon_flag'] = r.u8()
        m['toon_tex_idx'] = r.idx(3) if m['toon_flag'] == 0 else r.u8()
        m['comment'] = r.text(); m['surface_count'] = r.i32()
        materials.append(m)
    model['materials'] = materials

    # Bone offsets are resolved by mmd_bones_extract.py (GF2 PMX has custom IK fields).
    model['bones'] = []
    return model

if __name__ == '__main__':
    import json, sys
    p = sys.argv[1] if len(sys.argv) > 1 else r'D:\workplace2\DL2\work\Mishty_米什缇01皮肤\GirlsFrontline MishtySSR0101.pmx'
    m = parse(p)
    print('name', m['name'], 'verts', len(m['vertices']), 'faces', len(m['faces']),
          'textures', len(m['textures']), 'materials', len(m['materials']), 'bones', len(m['bones']))
    for i, t in enumerate(m['textures']): print('  TEX', i, t['path'])
    for i, mt in enumerate(m['materials']):
        print('  MAT', i, mt['name_en'] or mt['name'], 'tex', mt['tex_idx'], 'diffuse', [round(x,3) for x in mt['diffuse']])
