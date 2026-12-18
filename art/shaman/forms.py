"""09 / Blender 5.2: blender -b --factory-startup -P studio.py -- [draft|final] [output directory] [neutral]."""
import bpy, bmesh, sys, json
from math import pi, sin, cos, radians, exp
from mathutils import Vector as V, Matrix
from pathlib import Path
src=Path(__file__).resolve().parent
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
final='final' in args
out=Path(args[1]).resolve() if len(args)>1 else src
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.view_settings.view_transform='Standard'
sc.view_settings.exposure=-.67
sc.render.film_transparent=True
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGBA'
sc.render.resolution_percentage=100
sc.cycles.samples=24 if final else 5
sc.cycles.max_bounces=4
sc.cycles.use_denoising=True
pref=bpy.context.preferences.addons['cycles'].preferences
try:
    pref.compute_device_type='OPTIX'; pref.refresh_devices()
    if any(d.type=='OPTIX' for d in pref.devices):
        for d in pref.devices: d.use=d.type=='OPTIX'
        sc.cycles.device='GPU'
except Exception as e: print(e)
sc.world=bpy.data.worlds.new('Skylight'); sc.world.use_nodes=True
sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.54,.51,.48,1)
sc.world.node_tree.nodes.get('Background').inputs[1].default_value=.75

def linear(h):
    return tuple(((n/255+.055)/1.055)**2.4 for n in bytes.fromhex(h))+(1,)
M={}
def mat(id,c,rough=.82,metal=0,tex=None):
    m=bpy.data.materials.new(id); M[id]=m; m.use_nodes=True
    m.diffuse_color=linear(c); m.roughness=rough; m.metallic=metal
    tree=m.node_tree; p=tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal
    p.inputs['Specular IOR Level'].default_value=.17
    if tex:
        n=tree.nodes.new('ShaderNodeTexImage'); n.image=bpy.data.images.load(str(src/tex)); n.image.pack(); n.location=(-450,260)
        tree.links.new(n.outputs['Color'],p.inputs['Base Color'])
# Author in centimetres. All part pivots and mesh data are stored in metres.
parts={}; objects=[]
def part(name,title,xyz):
    global owner
    owner=bpy.data.objects.new(name,None); owner['part']=title; parts[name]=owner
    sc.collection.objects.link(owner); owner.empty_display_type='PLAIN_AXES'; owner.empty_display_size=.018; owner.location=V(xyz)*.01

def mesh(name,vs,fs,shade,smooth=True,uv=None):
    data=bpy.data.meshes.new(name); data.from_pydata([V(x)*.01-owner.location for x in vs],[],fs); data.update()
    data.materials.append(M[shade]); ob=bpy.data.objects.new(name,data); sc.collection.objects.link(ob); ob.parent=owner
    if uv:
        layer=data.uv_layers.new(name='Print')
        for i,coords in enumerate(uv):
            for idx,xy in zip(data.polygons[i].loop_indices,coords): layer.data[idx].uv=xy
    bm=bmesh.new(); bm.from_mesh(data); bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert all(e.is_manifold for e in bm.edges),name
    if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(data);bm.free();data.update()
    for f in data.polygons: f.use_smooth=smooth and len(f.vertices)<=4
    objects.append(ob); return ob

def bevel(o,w,seg=2):
    m=o.modifiers.new('Hand softened edge','BEVEL');m.width=w*.01;m.segments=seg;m.harden_normals=True
    m=o.modifiers.new('Plane normals','WEIGHTED_NORMAL');m.keep_sharp=True
    return o

def box(name,p,size,shade,w=.22,rot=0,axis='Z'):
    r=Matrix.Rotation(radians(rot),3,axis); a,b,c=[s/2 for s in size]
    points=[V(p)+r@V((x,y,z)) for z in (-c,c) for x,y in [(-a,-b),(a,-b),(a,b),(-a,b)]]
    return bevel(mesh(name,points,[(0,1,2,3),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)],shade,False),w)

def lathe(name,rows,shade,n=20,power=2,warp=None,smooth=True,printed=None):
    # Profile rows: height, x and y radii, centre x and y. Angular UV seam faces rear.
    vs=[];fs=[];uv=[];l=len(rows)
    for j,row in enumerate(rows):
        z,a,b,x,y=(*row,0,0)[:5]
        for i in range(n):
            t=(i/n-.5)*2*pi; sx,sy=sin(t),-cos(t)
            r=(abs(sx)**power+abs(sy)**power)**(-1/power)
            v=V((x+a*sx*r,y+b*sy*r,z));vs.append(warp(v,t,j) if warp else v)
    for j in range(l-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;fs.append((a,b,b+n,a+n))
            if printed:
                v0,v1=[printed(rows[k][0]) for k in (j,j+1)];uv.append([(i/n,v0),((i+1)/n,v0),((i+1)/n,v1),(i/n,v1)])
    fs.extend([tuple(reversed(range(n))),tuple(range((l-1)*n,l*n))])
    return mesh(name,vs,fs,shade,smooth,uv)

def sweep(name,rows,shade,hint=(1,0,0),n=10,power=2,smooth=True):
    # Moving section planes follow the bend in the centreline.
    ctr=[V(r[:3]) for r in rows]; frames=[]; h=V(hint)
    for i,v in enumerate(ctr):
        d=(ctr[min(i+1,len(ctr)-1)]-ctr[max(0,i-1)]).normalized()
        b=d.cross(h).normalized(); h=b.cross(d).normalized(); frames.append((h,b))
    return lathe(name,[(i,*r[3:]) for i,r in enumerate(rows)],shade,n,power,lambda v,t,i:ctr[i]+v.x*frames[i][0]+v.y*frames[i][1],smooth)
