"""Blender 5.2: blender -b --factory-startup -P sculpt.py -- [draft|final] [output directory]."""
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
mat('Honey','e6ae55',.85,0,'Face.png'); mat('Cinnabar','ac392b',.92,0,'Band.png')
for k,c in {'Skin':'e2a553','Ear':'b76b34','Cocoa':'624127','Chestnut':'765033','Burnt':'452b1c','Acorn':'54351f','Red':'aa3829','Hem':'80261d','Lining':'201b18','Canvas':'42372c','Vest':'48392d','Braid':'70523a','Glove':'42372f','Leather':'563c29','Edge':'785137','Rubber':'292523','Boot':'62554a','Guard':'75695b','Trouser':'3d3932','Fold':'50483c','Sole':'302922','Lace':'a18762','Webbing':'674b32'}.items(): mat(k,c)
mat('Buckle','a08a68',.57,.44); mat('Rivet','ceb078',.53,.52)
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

part('Head','脸与耳朵',(0,0,51))
lathe('Cheeks',[(50.6,9,9,0,-1),(51.1,15.2,13,0,-1),(52.4,19.7,16.8,0,-1),(54.1,22,19,0,-.8),(56.8,23.42,20.45,0,-.5),(60,23.82,21.06,0,-.25),(64.5,23.85,21.28),(68.5,23.65,21.12),(74,23.2,20.5),(79,21,18),(84,12,12)],'Honey',48,2.52,printed=lambda z:(z-50.6)/33.4)
for s in (-1,1):
    # Shell-shaped ear with a tucked lobe and a recessed warm concha.
    normal=V((.8*s,-.6,0)); along=V((.6*s,.8,0)); center=V((23.6*s,-2,60.9))
    def pinna(v,t,i):return center+normal*v.z+along*(v.x+v.y*.23)+V((0,0,v.y))
    o=lathe('Pinna', [(-2.9,1.8,3),(-.35,3.85,5.63),(1.1,4.03,5.51),(2.04,3.4,4.78),(2.22,2.42,3.49),(1.48,1.93,2.91),(.74,1.24,2.1)],'Skin',16,2.17,pinna)
    o.data.materials.append(M['Ear'])
    for f in o.data.polygons:
        if f.index>=80:f.material_index=1

part('Hair','栗色发束',(0,0,79))
lathe('Crown',[(76,22,19),(81,23.3,20.9),(85,21.6,19.6),(88,18.8,17),(90,14,12),(91,8,7)],'Acorn',28,2.25)
# The primary locks sweep away from the forehead rather than radiating like a star.
locks=[(0,-10, -5,-3,99.9, 11,9,'Chestnut'),(-10,-5,-15,7,98.6,10,10,'Cocoa'),(11,-6,9,3,93.1,10.7,10,'Cocoa'),(-14,6,-19,17,92.8,8.5,9,'Acorn'),(0,6,-3,21,95,12,9,'Cocoa'),(12,6,17,16,91.5,9,9,'Acorn'),(0,13,-1,25,87.7,12,7,'Acorn'),(-16,-7,-22,-3,91.6,7.5,8,'Cocoa'),(17,-6,23,-7,90,6.7,8,'Chestnut'),(6,-13,9,-17,91.2,8,6,'Chestnut')]
for i,(x,y,tx,ty,top,a,b,m) in enumerate(locks):
    rows=[(81+(top-81)*h,a*w,b*w,x+(tx-x)*u,y+(ty-y)*u) for h,u,w in [(0,0,.85),(.25,.1,1),(.59,.39,.76),(.86,.78,.33),(1,1,.055)]]
    o=lathe('Quiff %02d'%i,rows,m,8,2.45,smooth=False);bevel(o,.24,1)
# Nape continues below the band but clears the front of the face.
def back(v,t,j):
    cut=max(0,min(1,(cos(t)+.28)*1.64))
    v.z+=(.9*sin(9*t)+.55*sin(15*t))*max(0,(5-j)/5)
    v.z+=cut*(68.3+j*.88-v.z)
    if j>=5:v.z=73+(j-5)*.8
    return v
# Shrink the inside cap before flattening it; the front rim is higher than the nape.
lathe('Nape',[(52.2,16,14),(54.5,21.5,17.7),(58,23.9,20.7),(62,24.4,21.8),(67,24.3,21.8),(73,22.8,20.2),(73.8,18,16)],'Burnt',40,2.42,back)
for s in [-1,1]:
    lathe('Temple',[(56.3,1,.85,s*22.3,-9),(59.5,2.1,2.3,s*22.6,-9.6),(65,2.86,4.4,s*21.95,-9.3),(71,3.3,5.1,s*20.6,-9)],'Acorn',10,2.2)
    for i in range(3):
        x,y=[(19,11),(13,16),(5,19)][i]
        lathe('Neck lock',[(50.3+i%2, .5,.6,s*x,y+1.8),(55,4.7,4.3,s*x,y),(62,6,4.8,s*x*.98,y-.3),(69,6,4.2,s*x*.9,y-1.5)],'Acorn',8,2.3,smooth=False)

part('Band','赤色头巾',(0,0,76))
def wrap(v,t,j):
    f=(v.z-68)/17.8
    v.z+=1.32*sin(t)-1.42*(1-cos(t))+.32*sin(3*t+.2)+.3*sin(4*t+f*2)*sin(t)**2+1.22*(.72+.28*cos(t))
    k=.2*sin(t*5+f*3)*sin(t)**2-.46*exp(-((f-.26-.13*sin(t*2))/.09)**2)*sin(t)**2
    v.x+=k*sin(t);v.y-=k*cos(t);return v
lathe('Printed wrap',[(68,23.4,21.1),(68.14,24.75,22.35),(68.74,25.15,22.78),(70,25.16,22.8),(72,25.09,22.72),(73,25.23,22.88),(74.3,25.27,22.92),(76.5,25.16,22.78),(80,25.04,22.7),(83.8,24.64,22.32),(85.25,24.27,21.97),(85.8,23.6,21.29),(85.65,21,18)],'Cinnabar',56,2.42,wrap,printed=lambda z:(z-68)/17.8)
part('Ties','布结与飘带',(-10,20,68))
lathe('Knot',[(62,3,2.8,-10,20),(63.5,5,4,-10,21),(68,5.55,4.7,-10,21),(72,4.7,4,-9,20),(73.5,2.7,2.7,-9,20)],'Red',12,2.65)
for i,rows in enumerate([[(-10,22,68,2.4,1.2),(-15,24,64,3.8,1.4),(-18,25,58,4.6,1.14),(-18.5,27,51,4.3,.95),(-22,28,46,3.9,.69),(-23,28.5,43,.36,.25)],[(-10,22,68,2,1.2),(-15,22,68,3.8,1.48),(-21,21,66,4,1.2),(-25,20,62,3.8,.79),(-28,19,61,.54,.32)]]):
    sweep('Ribbon',rows,'Hem' if i==0 else 'Red',(0,0,1) if i else (1,0,0),10,3.6)

part('Vest','短背心与护领',(0,0,32))
lathe('Jerkin',[(28,12,8),(32,13.4,9.5),(36,14.3,9.9),(40,15.3,10.5),(44,15.5,10.4),(47,14.6,9.4),(49,11,8.1),(50.6,8,6.9)],'Vest',24,2.65)
lathe('Roll collar',[(46.6,9.5,9.5),(47.7,12.8,10.9),(49.2,13,11.3),(51,12.8,10.6),(52.4,10,9.4)],'Lining',24,2.25,lambda v,t,i:v+V((0,0,-1.2*cos(t+.12*i))))
box('Storm flap',(0,-10.19,40.5),(2.65,1.02,13.7),'Canvas',.38)
box('Zipper',(0,-10.7,40.5),(.41,.38,12.7),'Braid',.12)
box('Pull',(0,-11,44.6),(1.16,.49,2.65),'Buckle',.2)
for s in (-1,1):
    sweep('Yoke',[(s*8.1,-9.05,33,1.96,.55),(s*8.68,-9.25,40.5,1.98,.73),(s*9.4,-8.22,45.7,2.1,.82),(s*10.32,-5.3,48.3,2.1,.84),(s*10.52,0,49,2.05,.86),(s*10,5.52,48.1,2.04,.8),(s*8.76,8.7,45,2.07,.79),(s*7.5,9.54,39,1.94,.7),(s*6.75,9.05,33,1.96,.48)],'Webbing',n=10,power=4)
    box('Slider',(s*8.73,-9.89,42.3),(4.53,1.06,2.34),'Buckle',.37,12*s)
    box('Keeper',(s*8.73,-10.48,42.3),(3.05,.36,1.22),'Leather',.11,12*s)
    box('Panel',(s*4.74,-10.13,37.6),(5.89,1.49,4.63),'Canvas',.53,8*s)
    box('Welt',(s*4.76,-10.84,38.93),(5.94,.87,1.85),'Braid',.29,8*s)
    box('Snap',(s*4.76,-11.36,38.8),(.76,.32,.76),'Buckle',.15)
part('Hips','裤腰',(0,0,29))
lathe('Trousers',[(22,10.8,6.7),(23,14.7,9),(26,16.3,10.25),(30,15,9.96),(33,13,8)],'Trouser',20,2.55)
part('Belt','腰带与侧包',(0,0,31))
lathe('Belt leather',[(28.2,14.6,9.97),(28.72,15.95,10.98),(29.38,15.9,10.91),(32.6,15.42,10.83),(33.2,15.42,10.7),(33.6,14.13,10.2)],'Leather',28,2.64)
box('Clasp',(0,-11.3,30.85),(7.52,1.8,4.52),'Buckle',.6)
box('Recess',(0,-12.21,30.85),(5.36,.43,2.66),'Lining',.21)
box('Tongue',(-1.15,-12.49,30.85),(3.48,.54,.83),'Buckle',.21)
for s in [-1,1]:
    box('Belt loop',(s*6.5,-10.67,31),(1.8,1.6,5.53),'Edge',.36,12*s)
    for k in (-1,1):
        box('Utility pocket',(s*14,k*5.6,30),(6.6,7.1,8),'Leather',1.13,31*s*k)
        box('Pocket flap',(s*14.46,k*6,31.8),(6.99,7.45,3.92),'Edge',.78,31*s*k)
        box('Pocket button',(s*17.57,k*7.86,31.3),(.69,1.21,1.21),'Buckle',.3,31*s*k)

for s,side,label in [(1,'.L','左'),(-1,'.R','右')]:
    part('Arm'+side,label+'臂',(s*15,0,43))
    def arm(name,rows,m,n=14,p=2):
        return sweep(name,[(s*x,y,z,a,b) for x,y,z,a,b in rows],m,(0,1,0),n,p)
    arm('Upper arm',[(12.5,0,45.2,3,3),(14.5,0,44.1,5.5,5.4),(16.7,0,42.8,6.1,5.9),(19.16,-.28,39.5,5.8,5.7),(21,-.83,36.7,5.12,4.92),(22.3,-1.31,34.8,4.96,4.77),(23.43,-1.98,32.67,5.32,5.07),(24.54,-2.85,30.78,5.19,4.86),(25.68,-3.65,28.77,4.31,4.14)],'Skin',16)
    arm('Armband',[(18,-.12,41.56,5.93,5.81),(18.28,-.18,41.12,6.25,6.18),(19.24,-.3,39.59,6.02,6.03),(19.46,-.32,39.22,5.61,5.55)],'Canvas')
    part('Glove'+side,label+'手与半指手套',(s*25.32,-3.45,29.6))
    arm('Cuff',[(23.13,-1.9,33.15,5.21,4.96),(23.4,-2.1,32.7,5.9,5.63),(25.08,-3.24,29.37,5.36,5.09),(25.64,-3.58,28.6,4.63,4.44)],'Glove',16,2.33)
    arm('Wrist strap',[(24.08,-2.49,31.47,5.8,5.53),(24.28,-2.6,31.12,5.94,5.67),(24.96,-3.1,29.85,5.8,5.53),(25.06,-3.21,29.63,5.42,5.28)],'Edge',16,2.4)
    arm('Palm',[(25.2,-3.68,29.4,4.32,3.75),(26.18,-4.36,27.2,5.05,4.11),(27.51,-4.99,24.48,5.73,4.01),(28.21,-5.39,22.32,5.54,3.56),(28.28,-5.5,21.58,4.98,2.6)],'Glove',14,2.65)
    for j in range(4):
        y=-9.2+j*2.5; z=22.38+(.48,0,.24,1.05)[j];x=28.45-(j-1.5)**2*.33
        arm('Finger welt',[(x-.59,y,z+1.64,1.41,1.92),(x+.24,y,z-.68,1.42,1.87),(x+.3,y,z-1.6,1.34,1.69)],'Leather',9)
        arm(['Index','Middle','Ring','Little'][j],[(x+.27,y,z-.85,1.15,1.48),(x+.34,y,z-2.25,1.21,1.56),(x-.04,y-.08,z-3.27,1.16,1.42),(x-.79,y-.16,z-4.19,1.01,1.18),(x-1.5,y-.18,z-4.48,.65,.66),(x-1.77,y-.18,z-4.5,.26,.32)],'Skin',10)
    arm('Thumb wrap',[(26.3,-7.55,26.18,2.31,2.64),(25.13,-9.34,24.74,2.03,2.2),(24.19,-10.22,23.47,1.72,1.95)],'Leather',10)
    arm('Thumb',[(24.95,-9.8,24.47,1.64,1.84),(23.97,-10.41,23.32,1.65,1.76),(23.09,-10.61,22.16,1.34,1.48),(22.93,-10.44,21.41,.67,.81),(22.93,-10.41,21.19,.32,.36)],'Skin',10)
    part('Leg'+side,label+'裤腿',(s*9.6,0,26))
    def leg(name,rows,m,n=16,p=2.52,fn=None):
        return lathe(name,[(z,a,b,s*x,y) for z,a,b,x,y in rows],m,n,p,fn)
    leg('Fatigues',[(13,6.91,7.21,12,0),(17,8.27,8.31,11.39,0),(19,8.76,8.58,11,-.64),(20.3,8.3,8.25,10.87,-.53),(22.51,9.11,9.46,10.27,-.54),(26,8.37,8.89,9.33,0),(29,6.94,7.6,8.51,0)],'Trouser',18,2.42,lambda v,t,j:v+V((0,0,.76*sin(2*t+j)*sin(j*pi/6))))
    box('Knee patch',(s*11,-8.65,21),(9.55,2.63,7.6),'Fold',1.19,4*s)
    part('Boot'+side,label+'靴',(s*11.8,0,13))
    leg('Outsole',[(0,9.23,13.7,11.92,-3.5),(.51,10.08,14.23,11.92,-3.5),(2.82,10.13,14.28,11.92,-3.5),(3.43,9.74,14.08,11.92,-3.5)],'Sole',24,3.22)
    leg('Midsole',[(2.79,9.8,14.1,11.92,-3.5),(3.4,10.12,14.36,11.92,-3.5),(4.03,10.11,14.29,11.92,-3.5),(4.51,9.8,14.01,11.92,-3.5)],'Leather',24,3.22)
    leg('Vamp',[(3.7,9.74,14.03,11.92,-3.5),(5,9.95,14.04,11.92,-3.5),(7.61,9.83,13.83,11.92,-3.48),(8.88,9.58,13.61,11.92,-3.21),(9.87,9.11,12.83,11.92,-2.91),(10.51,8.88,11.53,11.92,-1.97),(11.72,8.4,9.94,11.92,-.65),(13.94,8.69,9.2,11.92,-.23),(17.4,8.62,8.74,11.74,0)],'Boot',24,3.11)
    leg('Padded collar',[(14.5,8.57,9.15,11.83,-.16),(15.1,9.42,9.63,11.83,-.16),(17.52,9.47,9.68,11.83,-.16),(18.24,8.93,9.15,11.83,-.16),(18.42,8.1,8.19,11.83,-.16)],'Glove',20,2.67)
    box('Tongue pad',(s*11.92,-9.85,13.7),(9.51,2.11,8.64),'Leather',.94,19,'X')
    for z,y in [(11.38,-11.85),(13.43,-11.16),(15.43,-10.74)]:
        sweep('Lace',[(s*(11.92+x),y+abs(x)*.36,z+.1*x*s,.49,.43) for x in [-5,-3.9,0,3.9,5]],'Lace',(0,0,1),8,2.68)
    box('Strap buckle',(s*21.04,-1,16.23),(1.15,5.26,3.36),'Buckle',.48)
    box('Keeper',(s*21.58,-1,16.23),(.46,3.45,1.8),'Leather',.2)
    for j in [-1,0,1]:box('Tread',(s*11.92+4.68*j,-17.66,1.64),(2.86,.62,2.09),'Rubber',.23,-j*8)

