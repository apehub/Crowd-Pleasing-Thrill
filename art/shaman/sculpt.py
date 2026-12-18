"""09 | Shaman: modular figure in centimetres, facing -Y. Render via studio.py."""
from pathlib import Path
src=Path(__file__).resolve().parent
def load(name):
    path=src/(name+'.py');exec(compile(path.read_text(encoding='utf8'),str(path),'exec'),globals())
load('forms')
neutral='neutral' in args
stem='Shaman_A' if neutral else 'Shaman';suffix='A_' if neutral else ''
for key,value in dict(Sun='dbac5f',Ear='c68643',Hair='3b2922',Roots='221b19',Ink='1b1412',Cord='483127',Umber='6b4634',Oak='906242',Grip='392d28',Cuff='64594b',Wrap='796952',Ironwood='5f4132',Shirt='827048',Bark='51372a',Lining='493e2d',Hem='92815e',Boot='4b3c34',Toe='67554a',Sole='302b29',Pants='574e3a',Oxblood='752e21',PaintEdge='b3593d',Shadow='361d1a',Ivory='d6c59f',Enamel='f1dfb4',Ochre='9b5d35',Chestnut='744431',Sepia='593426',Quill='443027',Barb='ae7851',Indigo='324866',Petrol='375f76',Lake='426482',Cornflower='496d8b',Frost='7792a8',Navy='2b4056').items():mat(key,value,.83)
mat('Eye','080707',.87);mat('Brass','ad8855',.47,.48);mat('Antique','83603c',.6,.33)
mat('Lacquer','aa4935',.72,0,'Cedar.png');mat('Homespun','807250',.94,0,'Flax.png')
# Closed smooth section geometry; no open surfaces in either pose.
def oval(name,p,size,c,n=20,power=2.15,angle=0):
    r=Matrix.Rotation(radians(angle),3,'Y');a,b,h=size
    return lathe(name,[(h*sin(i*pi/12),a*cos(i*pi/12),b*cos(i*pi/12)) for i in [-5.9,-5,-4,-3,-2,-1,0,1,2,3,4,5,5.9]],c,n,power,lambda v,t,i:V(p)+r@v)
def line(name,path,width,c,hint=(0,0,1),n=8,power=2):return sweep(name,[(*p,width,width) for p in path],c,hint,n,power)
def seg(name,begin,end,profile,c,axis=(0,1,0),n=18,power=2.3):
    a=V(begin);b=V(end);return sweep(name,[(*a.lerp(b,f),u,v) for f,u,v in profile],c,axis,n,power)
def pin(p,d,r=.6,c='Brass'):
    a=V(p);b=V(d).normalized();h=(1,0,0) if abs(b.x)<.88 else (0,1,0)
    return sweep('Rivet',[(*(a+b*z*r),w*r,w*r) for z,w in [(-.76,.76),(-.13,1),(.22,.96),(.49,.71),(.54,.29)]],c,h,12)
def quilt(name,fn,n,m,c,edge=None):
    verts=[fn(i/n,j/m,k) for k in range(2) for j in range(m+1) for i in range(n+1)]
    w=n+1;N=w*(m+1);sides=[]
    for j in range(m):
        for i in range(n):
            a=j*w+i;sides.append((a,a+1,a+w+1,a+w))
    sides+= [tuple(x+N for x in f[::-1]) for f in list(sides)]
    loop=[*range(n),*range(n,N-w,w),*range(N-1,N-w,-1),*range(N-w,0,-w)]
    sides.extend((a,b,b+N,a+N) for a,b in zip(loop,loop[1:]+loop[:1]))
    o=mesh(name,verts,sides,c)
    if edge:
        o.data.materials.append(M[edge])
        for q in o.data.polygons:
            if q.index>=2*m*n:q.material_index=1
    return o
# Stitched patterns in local cloth space so mirrored sleeves retain their own print.
def clothuv(ob,scale=43):
    if ob.data.uv_layers:return
    data=ob.data;uv=data.uv_layers.new(name='Cotton')
    for f in data.polygons:
        n=f.normal;a=max(range(3),key=lambda i:abs(n[i]));x,y=[i for i in range(3) if i!=a]
        for j in f.loop_indices:
            v=data.vertices[data.loops[j].vertex_index].co*100;uv.data[j].uv=(v[x]/scale+.49+.037*a,v[y]/scale+.46+.16*a)
load('head')
load('outfit')
load('gesture')
# Set the staff and gripping hand as assemblies. Wrist geometry already follows the forearm.
if not neutral:
    for ob in objects:
        if ob.parent == parts['Glove.R'] and ob.name.startswith(('Palm','Curled finger','Thumb')):
            ob.location += V((.034,.0049,-.0125))
    parts['Staff'].location += V((.0359,.0049,0))
for ob in objects:
    if ob.data.materials[0].name in ('Lacquer','Homespun'):clothuv(ob,38)
