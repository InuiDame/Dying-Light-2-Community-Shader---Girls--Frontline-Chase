import bpy, json
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=r'D:\workplace2\DL2\work\output\Mishty_DL2_Adapted.blend')
o=bpy.data.objects['Mishty_Body']; m=o.data
ids={g.name.lower():g.index for g in o.vertex_groups}
keys=[k for n,k in ids.items() if n in ('head','neck') or 'hair' in n or 'face' in n or 'eye' in n]
counts={}
for poly in m.polygons:
    hit=False; names=[]
    for vi in poly.vertices:
        for g in m.vertices[vi].groups:
            if g.group in keys and g.weight>0.02:
                hit=True
                names.append(next(n for n,i in ids.items() if i==g.group))
    mat=m.materials[poly.material_index].name if poly.material_index<len(m.materials) else ''
    k=(hit,mat)
    counts[k]=counts.get(k,0)+1
print(sorted(((str(k),v) for k,v in counts.items()), key=lambda x:-x[1])[:40])
