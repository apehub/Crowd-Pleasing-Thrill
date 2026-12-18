"""blender -b --factory-startup --python-exit-code 1 -P studio.py -- final OUTPUT [neutral] [unmasked]
Run once per pose (neutral = A pose). Add unmasked for the optional four stills only.
The complete .blend / .glb are saved only when unmasked is omitted.
"""
import sys,bpy,math
from pathlib import Path
src=Path(__file__).resolve().parent
exec(compile((src/'sculpt.py').read_text('utf8'),'sculpt.py','exec'))
sc.camera=None
sc.cycles.samples=32 if final else 5
sc.cycles.max_bounces=4
sc.view_settings.exposure=-.74
sc.world.node_tree.nodes.get('Background').inputs[1].default_value=.44
sc.render.use_persistent_data=True
sc.render.resolution_x=sc.render.resolution_y=1450 if final else 670

def lamp(name,position,power,diameter,tint):
    light=bpy.data.lights.new(name,'AREA');light.shape='DISK';light.energy=power;light.size=diameter;light.color=tint
    ob=bpy.data.objects.new(name,light);sc.collection.objects.link(ob);ob.location=position
    ob.rotation_euler=(V((0,0,.49))-ob.location).to_track_quat('-Z','Y').to_euler();ob.hide_set(True)
lamp('Silk',(.87,-1.93,2.32),91,1.52,(1,.96,.86))
lamp('Softbox',(-1.38,-1.67,1.26),37,1.93,(.91,.95,1))
lamp('Sky card',(-.84,-.79,1.54),5.2,.41,(.83,.92,1))
lamp('Sunset',(-.68,1.38,2.16),73,1.31,(1,.84,.62))
cam=bpy.data.objects.new('Cabinet',bpy.data.cameras.new('Orthographic'));sc.collection.objects.link(cam);sc.camera=cam
cam.data.type='ORTHO';cam.hide_set(True)
bpy.context.view_layer.update()
from mathutils.bvhtree import BVHTree
def audit():
    graph=bpy.context.evaluated_depsgraph_get(); trees=[];broken=[];cross=[];links={o.name:set() for o in objects};triangles=0
    for o in objects:
        obj=o.evaluated_get(graph); d=obj.to_mesh();d.calc_loop_triangles()
        vs=[obj.matrix_world@v.co for v in d.vertices];ff=[tuple(t.vertices) for t in d.loop_triangles];triangles+=len(ff)
        bm=bmesh.new();bm.from_mesh(d)
        if not all(e.is_manifold and e.is_contiguous for e in bm.edges) or bm.calc_volume(signed=True)<=0:broken.append(o.name)
        bm.free()
        tree=BVHTree.FromPolygons(vs,ff,all_triangles=True)
        hits=[(ff[i],ff[j]) for i,j in tree.overlap(tree) if i<j and not set(ff[i]).intersection(ff[j])]
        if hits:
            cross.append(o.name)
            print('LOCAL INTERSECTION',o.name,len(hits),hits[:3],flush=True)
        lo=[min(v[i] for v in vs) for i in range(3)];hi=[max(v[i] for v in vs) for i in range(3)]
        for other,t,low,high in trees:
            if any(hi[k]<low[k] or high[k]<lo[k] for k in range(3)):continue
            if t.overlap(tree):links[o.name].add(other);links[other].add(o.name)
        trees.append((o.name,tree,lo,hi));obj.to_mesh_clear()
    rest=set(links);groups=[]
    while rest:
        todo={rest.pop()};g=set(todo)
        while todo:
            f=todo.pop();q=links[f]&rest;g.update(q);todo.update(q);rest-=q
        groups.append(sorted(g))
    groups.sort(key=len,reverse=True);print('CHECK',stem,len(objects),'meshes',len(parts),'parts',triangles,'triangles','islands',list(map(len,groups)),'detached',groups[1:],'self intersections',cross,flush=True)
    if not neutral:
        for prop,hand in [('Staff','Glove.R')]:
            touches=[(o.parent.name,o.name) for o in objects if o.parent.name!=prop and any(bpy.data.objects[n].parent.name==prop for n in links[o.name])]
            print('PROP CONTACT',prop,touches,flush=True)
            if final:assert {p for p,n in touches}=={hand},touches
    print('NON-MANIFOLD / WINDING / VOLUME',broken,flush=True)
    if final:assert len(groups)==1 and not cross and not broken, (groups[1:],cross,broken)
if final or 'skipcheck' not in args:audit()
# An optional render pass only: never replace the full GLBs or source projects with a hidden mask.
bare='unmasked' in args
if bare:
    suffix+='Unmasked_'
    for ob in objects:ob.hide_render=ob.parent.name in {'Mask','Emblem','Veil'}

def view(name,yaw,pitch):
    t,p=radians(yaw),radians(pitch);direction=V((sin(t)*cos(p),-cos(t)*cos(p),sin(p)))
    rot=(-direction).to_track_quat('-Z','Y');cam.rotation_euler=rot.to_euler(); right=rot@V((1,0,0));up=rot@V((0,1,0))
    vs=[o.matrix_world@v.co for o in objects for v in o.data.vertices];x=[v.dot(right) for v in vs];y=[v.dot(up) for v in vs]
    ctr=right*((min(x)+max(x))/2)+up*((min(y)+max(y))/2);cam.location=ctr+direction*4
    span=max(max(y)-min(y),max(x)-min(x));cam.data.ortho_scale=span*1.115
    cam.data.type='ORTHO'
    if name=='Portrait':
        # Mild perspective, with the entire silhouette fitted in projected coordinates.
        cam.data.type='PERSP';cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36
        dist=5.1
        for _ in range(3):
            xy=[(v.dot(right)-ctr.dot(right),v.dot(up)-ctr.dot(up),dist-v.dot(direction)) for v in vs]
            xl,xh=min(a/d for a,b,d in xy),max(a/d for a,b,d in xy)
            yl,yh=min(b/d for a,b,d in xy),max(b/d for a,b,d in xy)
            ctr+=right*((xl+xh)*dist/2)+up*((yl+yh)*dist/2)
        cam.location=ctr+direction*dist;cam.data.lens=36/(max(xh-xl,yh-yl)*1.115)
        ctr+=direction*(.5*min(v.dot(direction) for v in vs)+.5*max(v.dot(direction) for v in vs))
    return ctr
ctr=view('Portrait',25.2,8.2)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active;sp.overlay.show_overlays=False;sp.clip_start=.001
            sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_location=ctr;sp.region_3d.view_distance=1.62;sp.region_3d.view_perspective='ORTHO'
            sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO';sp.shading.show_cavity=True
if final and not bare:
    bpy.ops.object.select_all(action='DESELECT')
    for o in list(parts.values())+objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.gltf(filepath=str(out/(stem+'.glb')),export_format='GLB',use_selection=True,export_extras=True,export_apply=True,export_animations=False,export_materials='EXPORT',export_yup=True,export_image_format='AUTO')
    bpy.ops.object.select_all(action='DESELECT');bpy.context.preferences.filepaths.save_version=0
    sc.render.filepath='//'+suffix+'Portrait.png';bpy.ops.wm.save_as_mainfile(filepath=str(out/(stem+'.blend')))
if 'check' not in args:
    for name,y,p in [('Portrait',25.2,8.2),('Front',0,0),('Side',-90,0),('Back',180,0),('Other',90,0)]:
        if (bare and name=='Other') or ('quick' in args and name!='Portrait'):continue
        view(name,y,p);sc.render.filepath=str(out/(suffix+name+'.png'));bpy.ops.render.render(write_still=True)
print('FINISHED',stem,flush=True)
