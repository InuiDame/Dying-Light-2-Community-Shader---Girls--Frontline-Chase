import bpy, os, json
p=r'D:\workplace2\DL2\work\少前2渲染_extracted\ܽ�� ��ǰ2��Ⱦ��ԭ.blend'
bpy.ops.wm.open_mainfile(filepath=p)
print('FILE', bpy.data.filepath)
print('MATERIALS', len(bpy.data.materials))
for m in bpy.data.materials:
    print('MAT', m.name, 'use_nodes', m.use_nodes, 'nodes', len(m.node_tree.nodes) if m.use_nodes else 0)
    if m.use_nodes:
        print(' NODES', [n.bl_idname+':'+n.name for n in m.node_tree.nodes][:30])
        print(' LINKS', len(m.node_tree.links))
print('NODEGROUPS', len(bpy.data.node_groups))
for ng in bpy.data.node_groups:
    if ng.bl_idname=='ShaderNodeTree': print('NG',ng.name,'nodes',len(ng.nodes),'links',len(ng.links))
