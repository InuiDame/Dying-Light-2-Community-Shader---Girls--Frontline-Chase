import bpy, json
from pathlib import Path
SOURCE=Path(r'D:\workplace2\DL2\work\output\Mishty_DL2_Adapted.blend')
OUT=Path(r'D:\workplace2\DL2\shader_runtime\report\fpp_head_neck_audit_mishty.json')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
obj=bpy.data.objects.get('Mishty_Body')
arm=bpy.data.objects.get('DL2_player_armature')
if not obj or not arm: raise RuntimeError('missing body/armature')
head_names={'head','neck','neck1','face','jaw','eye_l','eye_r','hair'}
found=[]
for vg in obj.vertex_groups:
    n=vg.name.lower()
    if n in head_names or any(x in n for x in ('head','neck','face','eye','hair')):
        found.append(vg.name)
indices={n:obj.vertex_groups[n].index for n in found}
weights={n:0 for n in found}
verts_by={n:[] for n in found}
for v in obj.data.vertices:
    for g in v.groups:
        for n,i in indices.items():
            if g.group==i and g.weight>0.001:
                weights[n]+=g.weight
                verts_by[n].append(v.index)
co=[v.co for v in obj.data.vertices]
all_idx=sorted(set(i for xs in verts_by.values() for i in xs))
bounds=None
if all_idx:
    pts=[co[i] for i in all_idx]
    bounds={axis:[min(p[k] for p in pts),max(p[k] for p in pts)] for k,axis in enumerate(('x','y','z'))}
report={'source':str(SOURCE),'body_vertices':len(obj.data.vertices),'head_neck_vertex_groups':found,'weighted_vertex_counts':{k:len(set(v)) for k,v in verts_by.items()},'weight_sum':weights,'union_vertex_count':len(all_idx),'union_bounds':bounds,'armature_bones':[b.name for b in arm.data.bones if any(x in b.name.lower() for x in ('head','neck'))], 'recommendation':'FPP should use a head/neck-hidden torso variant; preserve clavicle/shoulder weights and do not move the neck joint.'}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
