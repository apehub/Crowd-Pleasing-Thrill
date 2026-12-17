"""Read-only checks: blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P verify.py"""
import bpy,struct,json,sys
from pathlib import Path
from math import isfinite
from collections import Counter
root=Path(sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else Path(__file__).parent)

def inspect(mode):
    bpy.context.view_layer.update()
    data=bpy.context.scene.objects
    graph=bpy.context.evaluated_depsgraph_get()
    assert not any(o.type=='ARMATURE' for o in data)
    parts={o.name:o['part'] for o in data if 'part' in o}
    counts=Counter();pts=[];materials=set();tri=0;modifiers=0
    for o in data:
        if o.type!='MESH':continue
        assert o.parent and o.parent.name in parts and o.data.polygons, o.name
        counts[o.parent.name]+=1
        assert o.data.materials and all(o.data.materials),o.name
        materials.update(m.name for m in o.data.materials)
        obj=o.evaluated_get(graph);mesh=obj.to_mesh();mesh.calc_loop_triangles()
        tri+=len(mesh.loop_triangles);modifiers+=len(o.modifiers)
        if o.data.materials[0].name in ('HelmetPaint','RedCloth'):assert mesh.uv_layers
        pts.extend([tuple(obj.matrix_world@v.co) for v in mesh.vertices]);obj.to_mesh_clear()
    assert set(parts)==set(counts)
    assert all(isfinite(x) for p in pts for x in p)
    bbox=[(min(x),max(x)) for x in zip(*pts)]
    assert abs(bbox[2][0])<1e-5 and .97<bbox[2][1]<1.02,bbox
    tex={i.name for i in bpy.data.images if i.packed_file}
    if mode=='BLEND':
        assert {'Iron.png','Rust.png'}<=tex and modifiers>0,tex
        assert bpy.context.scene.camera is not None
    print('READBACK',mode,sum(counts.values()),'meshes',tri,'triangles',len(parts),'parts',len(materials),'materials',len(tex),'packed textures',modifiers,'modifiers',bbox,flush=True)
    return parts,counts,tri,materials,bbox
for name in ['Sapper','Sapper_A']:
    glb=(root/(name+'.glb')).read_bytes();h,v,size,j,t=struct.unpack_from('<4sIIII',glb)
    assert (h,v,size,t)==(b'glTF',2,len(glb),0x4e4f534a)
    doc=json.loads(glb[20:20+j]); assert not doc.get('skins') and not doc.get('animations')
    assert len(doc['images'])==2 and all('bufferView' in t and 'uri' not in t for t in doc['images'])
    assert not any('uri' in b for b in doc['buffers'])
    groups={o['name']:o['extras']['part'] for o in doc['nodes'] if o.get('extras',{}).get('part')}
    assert {'Helmet','Goggles','Strap','Hair','Head','Eyes','Scarf','Knot','Pack','Belt','Pouch','Tube.R','Tube.L','Glove.L','Glove.R'}<=groups.keys()
    assert {p for p in groups if p in ('Orb','Spark')}==({'Orb','Spark'} if name=='Sapper' else set())
    assert len(groups)==(26 if name=='Sapper' else 24)
    assert bpy.ops.wm.open_mainfile(filepath=str(root/(name+'.blend')),load_ui=False,use_scripts=False)=={'FINISHED'}
    a=inspect('BLEND')
    assert groups==a[0] and len(doc['meshes'])==sum(a[1].values())
    assert sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])==a[2]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=str(root/(name+'.glb')))=={'FINISHED'}
    b=inspect('GLB')
    for i in range(4): assert a[i]==b[i],(i,a[i],b[i])
    assert all(abs(x-y)<1e-5 for u,v in zip(a[4],b[4]) for x,y in zip(u,v))
    print('VERIFIED',name,flush=True)
