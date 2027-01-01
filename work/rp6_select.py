"""Selective RP6L resource pack inspector/extractor (DL2, version 4)."""
import struct, sys, os, zlib, json

ENTRY_SIZE = 16  # sizeof(ResourceEntryHeader): 3*uint32 + 2*int16

def read_structs(f, count, fmt):
    size = struct.calcsize(fmt)
    data = f.read(size * count)
    return [struct.unpack_from(fmt, data, i * size) for i in range(count)]

def main():
    rpack = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'list'
    patterns = sys.argv[3:] if len(sys.argv) > 3 else []
    out_dir = r'D:\workplace2\DL2\work\dl2_assets'

    with open(rpack, 'rb') as f:
        hdr = f.read(36)
        magic, version, flags, phys_count, type_count, names_count, names_size, log_count, align = struct.unpack('<4s8I', hdr)
        assert magic == b'RP6L', magic
        dtypes = read_structs(f, type_count, '<5I')       # Bitfields, DataFileOffset, DataByteSize, CompressedByteSize, ResourceCount
        phys = read_structs(f, phys_count, '<3I2h')       # Bitfields, DataOffset, DataByteSize, CompressedByteSize, ReferencedResource
        logs = read_structs(f, names_count, '<3I')        # Bitfields, FirstNameIndex, FirstResource
        name_idx = read_structs(f, names_count, '<I')
        name_idx = [x[0] for x in name_idx]
        names_buf = f.read(names_size)
        file_len = os.path.getsize(rpack)

        def get_name(off):
            end = names_buf.find(b'\0', off)
            return names_buf[off:end].decode('ascii', 'replace')

        resources = []
        for i, lg in enumerate(logs):
            bitfields, first_name, first_res = lg
            ftype = (bitfields >> 16) & 0xFF
            count = bitfields & 0xFF
            name = get_name(name_idx[i])
            parts = []
            for p in range(count):
                idx = first_res + p
                if idx >= len(phys): break
                pb, p_off, p_size, p_csize, p_ref = phys[idx]
                sec = pb & 0xFF
                if sec >= len(dtypes): break
                dtype = dtypes[sec]
                base_off = dtype[1] * ENTRY_SIZE  # DL2: count of ResourceEntryHeader
                abs_off = base_off + p_off * ENTRY_SIZE
                parts.append((sec, abs_off, p_size, dtype[3]))
            resources.append({'name': name, 'type': ftype, 'parts': parts})

        if mode == 'list':
            print('version', version, 'types', type_count, 'phys', phys_count, 'logical', names_count)
            for t, d in enumerate(dtypes):
                print('  type', t, 'bitfields', hex(d[0]), 'offset_hdr', d[1], 'data_size', d[2], 'compressed_size', d[3], 'res_count', d[4], 'abs_bytes', d[1]*ENTRY_SIZE)
            if patterns:
                for r in resources:
                    if any(p.lower() in r['name'].lower() for p in patterns):
                        print('  RES', r['type'], r['name'], 'parts', len(r['parts']), 'sizes', [p[2] for p in r['parts']])
            else:
                for r in resources[:40]:
                    print('  RES', r['type'], r['name'])
            return

        # Decompress sections lazily
        dec_cache = {}
        def get_section(sec):
            if sec in dec_cache: return dec_cache[sec]
            dt = dtypes[sec]
            csize = dt[3]
            if csize <= 0:
                dec_cache[sec] = None
                return None
            base = dt[1] * ENTRY_SIZE
            f.seek(base)
            blob = f.read(csize)
            if blob[:2] == b'\x78':
                dec = zlib.decompress(blob)
            else:
                # LZMA raw with 5-byte props followed by 8-byte size
                import lzma
                props = blob[:5]
                # convert to .xz? use raw filter with properties
                lc = props[0] % 9
                lp = (props[0] // 9) % 5
                pb = props[0] // 45
                dict_size = struct.unpack_from('<I', blob, 1)[0]
                filt = [{'id': lzma.FILTER_LZMA1, 'lc': lc, 'lp': lp, 'pb': pb, 'dict_size': dict_size}]
                dec = lzma.decompress(blob[5:], format=lzma.FORMAT_RAW, filters=filt)
            dec_cache[sec] = dec
            print('  decompressed section', sec, len(dec), flush=True)
            return dec

        os.makedirs(out_dir, exist_ok=True)
        manifest = []
        for r in resources:
            if not any(p.lower() in r['name'].lower() for p in patterns):
                continue
            parts_data = []
            for sec, abs_off, p_size, csize in r['parts']:
                dec = get_section(sec)
                if dec is not None:
                    part = dec[abs_off:abs_off + p_size]
                else:
                    f.seek(abs_off)
                    part = f.read(p_size)
                parts_data.append(part)
            if not parts_data: continue
            safe = r['name'].replace('/', '_').replace('\\', '_')
            files = []
            for pi, pdata in enumerate(parts_data):
                dst = os.path.join(out_dir, f'{safe}_part{pi}.bin')
                with open(dst, 'wb') as o: o.write(pdata)
                files.append(dst)
            manifest.append({'name': r['name'], 'type': r['type'], 'sizes': [len(p) for p in parts_data], 'files': files})
            print('  EXTRACT', r['name'], r['type'], [len(p) for p in parts_data], flush=True)
        with open(os.path.join(out_dir, 'manifest.json'), 'w', encoding='utf-8') as o:
            json.dump(manifest, o, ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
