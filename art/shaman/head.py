# 09 / Shaman. The carving is a closed curved shell, with through-holes and three open notches.
from mathutils.geometry import delaunay_2d_cdt
from math import sqrt
part('Head','蜜金面庞与双耳',(0,0,59))
lathe('Face',[(43.5,6,6),(44,10,9),(45,13.8,12.2),(47.8,16.87,14.2),(51,18.26,15.59),(56,18.85,16.48),(60,18.95,16.55),(65,18.62,16.19),(69.9,16.9,15.23),(73.3,13.54,11.9),(75.8,8.6,7.42),(76.6,2.1,2.02)],'Sun',36,2.4)
for s in (-1,1):
    oval('Ear',(18.89*s,-.77,58.65),(4.69,4.17,5.37),'Sun',20,2.3)
    oval('Inner ear',(s*20.96,-3.28,58.6),(1.87,1.71,2.84),'Ear',16)
part('Eyes','黑色椭圆眼',(0,-15,59.12))
def skin_at(x):return -16.55*(1-abs(x/18.95)**2.4)**(1/2.4)
for s in (-1,1):
    def face_eye(v,t,k):
        v.x+=s*8.28;v.y+=skin_at(v.x)-.01;v.z+=58.3;return v
    lathe('Onyx eye',[(4.28*sin(t*pi/12),2.87*cos(t*pi/12),.74*cos(t*pi/12)) for t in (-5.9,-5,-3,-1,0,1,3,5,5.9)],'Eye',18,2,face_eye)
part('Hair','深棕短发与鬓角',(0,6,62))
def hair(v,t,k):
    v.z=[46.6,48.5,52.4,58,63.8,69,73.5,76.95,78.13][k]+((1+cos(t))*.5)**1.86*[23.1,22.35,19.35,14.78,10.11,5.78,2.3,.12,0][k]+.58*sin(7*t)*(1-k/8);v.y+=1.32;return v
lathe('Sable hair',[(46.6,14.5,13.9),(48.5,17.65,16.3),(52.4,19.12,17.42),(58,19.94,18.36),(63.8,20.03,18.8),(69,18.7,17.45),(73.5,15.03,14.56),(76.95,9.06,9.11),(78.13,3.3,3)],'Hair',36,2.22,hair)
for s in (-1,1):
    oval('Temple',(s*18.32,-5.62,61.36),(2.41,3.27,5.44),'Hair',16,2.7,6*s)
    oval('Lock',(s*17.65,5,53.7),(2.86,4.11,5.15),'Roots',16,2.36,-s*13)
part('BrowBand','赤棕束额与侧扣',(0,0,68.61))
lathe('Band lining',[(63.1,18.93,17.54,0,.67),(63.51,20.32,18.65,0,.67),(68.6,20.1,18.53,0,.67),(71.1,19.16,17.68,0,.67),(71.51,17.62,16.26,0,.67)],'Oxblood',40,2.26)
lathe('Tanned band',[(64,19.76,18.39,0,.71),(64.48,20.62,18.98,0,.71),(68.26,20.48,18.78,0,.71),(70.31,19.44,18.2,0,.71),(70.51,18.1,17.1,0,.71)],'Lacquer',40,2.28)
for s in (-1,1):
    box('Side clasp',(s*18.67,-8.66,66.94),(1.27,3.51,5.7),'Oxblood',.41,19*s)
    pin((s*19.32,-8.93,67),(s,-.34,0),.82,'Antique')

def plane(x,z):return -20.5+.014*x*x+.000041*x**4+.0028*(z-59.5)**2
# Map a constrained planar triangulation to two parallel curved surfaces. Keep negative space real.
def carved(name,border,cutouts,front,back,shade,side,step=1.45):
    rings=[border]+cutouts
    def contains(poly,x,y):
        c=False
        for (u,v),(w,t) in zip(poly,poly[1:]+poly[:1]):
            if (v>y)!=(t>y) and x<(w-u)*(y-v)/(t-v)+u:c=not c
        return c
    def inside(x,y):return contains(border,x,y) and not any(contains(loop,x,y) for loop in cutouts)
    pts=[];edges=[]
    for loop in rings:
        ids=[]
        for (x,z),(r,h) in zip(loop,loop[1:]+loop[:1]):
            count=max(1,round(((x-r)**2+(z-h)**2)**.5/step))
            for i in range(count):
                ids.append(len(pts));pts.append(V((x+(r-x)*i/count,z+(h-z)*i/count)))
        edges+=list(zip(ids,ids[1:]+ids[:1]))
    span=[(min(u),max(u)) for u in zip(*border)]
    for i in range(int((span[0][1]-span[0][0])/step)):
        for j in range(int((span[1][1]-span[1][0])/step)):
            p=V((span[0][0]+(i+.43)*step,span[1][0]+(j+.41)*step))
            if inside(*p) and all((p-v).length>.42*step for v in pts):pts.append(p)
    # Track input region IDs instead of sampling the centre of nearly collinear boundary triangles.
    outlines=[];start=0
    for i,(a,b) in enumerate(edges):
        if b==start:
            outlines.append(list(range(start,i+1)));start=i+1
    for indices in outlines:
        if sum(pts[i].cross(pts[j]) for i,j in zip(indices,indices[1:]+indices[:1]))<0:indices.reverse()
    q,_,tris,_,_,regions=delaunay_2d_cdt(pts,[],outlines,0,.0001,True)
    faces=[];open_edges={}
    for tri,region in zip(tris,regions):
        if set(region)!={0}:continue
        faces.append(tuple(tri))
        for a,b in zip(tri,tri[1:]+tri[:1]):
            k=tuple(sorted((a,b)))
            if k in open_edges:del open_edges[k]
            else:open_edges[k]=(a,b)
    from collections import Counter
    counts=Counter(i for pair in open_edges.values() for i in pair)
    assert len(open_edges)==len(edges) and set(counts.values())=={2},name
    n=len(q);fs=faces+[tuple(i+n for i in reversed(f)) for f in faces]+[(a,b,b+n,a+n) for a,b in open_edges.values()]
    vs=[(x,plane(x,z)+y,z) for y in (front,back) for x,z in q]
    o=mesh(name,vs,fs,shade);o.data.materials.append(M[side]);uv=o.data.uv_layers.new(name='Carving')
    for f in o.data.polygons:
        if f.index>=len(faces)*2:f.material_index=1;f.use_smooth=False
        for idx in f.loop_indices:
            x,z=q[o.data.loops[idx].vertex_index%n];uv.data[idx].uv=(.5+x/39,(z-39)/42)
    return o

def loop2(x,z,w,h,n=32):return [(x+w*cos(i*2*pi/n),z+h*sin(i*2*pi/n)) for i in range(n)]
part('Veil','面具内衬与深色眼窝',(0,-16.8,57.8))
for s in (-1,1):
    def eye_pad(u,v,k):
        x=s*(2+12.1*u);z=52.77+13.6*v;return (x,plane(x,z)+1.52+2.48*k,z)
    quilt('Black inset',eye_pad,10,7,'Eye','Shadow')
def chin(u,v,k):
    x=(u-.5)*28.8;z=42.2+4.6*(x/15)**2+11.85*v;return (x,plane(x,z)+1.56+4.62*k,z)
quilt('Dark veil',chin,22,7,'Ink','Shadow')
part('Mask','朱漆木面具与三道下槽',(0,-17.5,60))
half=[(0,78.9),(4.8,78.54),(9.34,77.47),(13.7,75.64),(16.55,73.39),(18.06,70.32),(18.51,66.3),(18.48,54),(18.32,47.1),(17.88,46.14),(12.4,44.22),(10.05,43.4),(9.9,51.97),(8.48,51.86),(8.41,42.95),(2.77,41.08),(2.64,52.41),(0,52.41)]
maskline=half+[(-x,z) for x,z in half[-2:0:-1]];holes=[loop2(s*8.68,59.87,4.27,4.93,40) for s in (-1,1)]
carved('Pierced cedar',maskline,holes,0,1.96,'Lacquer','Oxblood',1.21)
# Ring of rubbed lacquer lies on the front lip of each aperture.
for s in (-1,1):
    def eye_rim(u,v,k):
        a=u*2*pi*.998; x=s*8.68+(4.24+.39*v)*cos(a);z=59.87+(4.91+.39*v)*sin(a)
        return (x,plane(x,z)-.09+.19*k+.065*v,z)
    quilt('Rubbed rim',eye_rim,40,2,'PaintEdge','Oxblood')
    x=16.44*s;pin((x,plane(x,69.34)-.03,69.34),(.93*s,-.93,.15),.7,'Antique')
part('Emblem','象牙色骷髅额徽',(0,-20,69.6))
curve=[(0,76.04),(2.31,75.72),(4.27,74.61),(5.76,72.96),(6.48,70.68),(6.26,68.67),(5.15,67.31),(3.53,66.3),(3.39,65.41),(4,64.83),(3.2,63.3),(2.11,63.55),(2.01,64.86),(.86,64.86),(.8,63.9),(0,63.9)]
carved('Bone crest',curve+[(-x,z) for x,z in curve[-2:0:-1]],[loop2(s*2.68,70.28,1.68,2.13,22) for s in (-1,1)]+[[(-.61,66.88),(.61,66.88),(.19,67.86),(-.12,67.94)]],-.55,.45,'Enamel','Ivory',.87)

# Each vane has a central fold, swept tip and small side nicks. Banded colour is real face material.
def feather(name,base,tip,w,normal,colors,bend,twist=0):
    a,b=V(base),V(tip);d=(b-a).normalized();n=V(normal).normalized();r=d.cross(n).normalized();n=r.cross(d).normalized()
    def center(t):return a.lerp(b,t)+V(bend)*sin(pi*t)
    def point(x,t,k):
        half=w*(.012+.988*(1-t)**1.1*(.36+3.84*t))
        width=half*(1-.21*exp(-((t-.55)/.018)**2)*max(0,x)-.18*exp(-((t-.72)/.024)**2)*max(0,-x))
        side=r*cos(t*twist)+n*sin(t*twist);face=n*cos(t*twist)-r*sin(t*twist)
        return center(t)+side*(width*x)+face*((.16+.112*half)*(1-2*k)+half*.23*(1-abs(x)))
    ob=quilt(name,lambda u,t,k:point(2*u-1,t,k),4,18,colors[0],colors[2]);ob.data.materials.append(M[colors[1]])
    for f in ob.data.polygons:
        i=f.index
        if i>=144:continue
        j=(i%72)//4;col=i%4
        if j+(1 if col in (1,2) else 0) in (3,12):f.material_index=1
        elif col>=2:f.material_index=2
        f.use_smooth=False
    line('Shaft', [point(0,t,0) for t in [0,.18,.32,.47,.6,.75,.86]],.105 if w<5 else .149,colors[2],r,6)
part('Crown','靛蓝羽冠',(0,-8.2,74))
for k,(a,b,w,colors,bend,twist) in enumerate([
 ((-11.3,-9.7,69),(-16.32,-6.17,93.25),4.63,('Petrol','Navy','Lake'),(-1.58,-1.4,.4),-.21),
 ((-5.19,-12.4,71.38),(-1.36,.31,99.84),5.79,('Lake','Indigo','Cornflower'),(-1.39,-3.12,.51),.07),
 ((1.72,-11.5,72.82),(12.52,2.1,95.49),5.87,('Lake','Navy','Petrol'),(-.46,-2.48,1.18),.08),
 ((9.33,-9.87,70.24),(23.38,6.24,87.8),5.03,('Petrol','Navy','Lake'),(.86,-2.2,1.42),.17)]):
    feather('Indigo primary',a,b,w,(.06,-1,.22),colors,bend,twist)
part('Fan','侧展棕羽与后冠',(0,5.5,69))
for s in (-1,1):
    feather('Temple quill',(s*14.03,-5.96,68),(s*25.2,7.78,79.8),4.2,(s*.34,-1,.44),('Ochre','Sepia','Chestnut'),(s*1.23,-1.24,1.96),s*.12)
    feather('Small rusty feather',(s*9.64,1.7,70.41),(s*16.25,15.5,79.04),4.03,(s*.63,-.32,1),('Chestnut','Quill','Sepia'),(s*.93,.48,1.54),.12)
    feather('Small plume',(s*3.9,5.46,69.09),(s*5.88,19.94,79.1),4.39,(.1,.3,1),('Chestnut','Quill','Sepia'),(.67*s,1.29,1.81),.04)
part('Mantle','后脑层叠羽饰',(0,14.2,60.2))
for s in (-1,1):
    for i,(x,y,z) in enumerate([(25.94,14.25,58.6),(25.68,17.4,48.32),(22.3,20.66,40.86)]):
        feather('Nape plume',(s*(14.61-i*.46),7.68,63.74-i*4.33),(s*x,y,z),4.27,(s*.62,-.77,.53),('Chestnut' if i==1 else 'Sepia','Quill','Ironwood'),(s*1.17,.13,1.59),-.18*s)
    for i in range(2):
        feather('Nape cover',(s*5.11,12.82,64-i*6),(s*(10.61+i),26.26,50-i*11.57),6.3,(s*.42,.9,.67),('Sepia','Quill','Chestnut'),(1.6*s,2.72,.31),.12*s)
