"""07 | Sniper: modular figure in centimetres, facing -Y. Render via studio.py."""
from pathlib import Path
src=Path(__file__).resolve().parent
def load(name):
    path=src/(name+'.py');exec(compile(path.read_text(encoding='utf8'),str(path),'exec'),globals())
load('forms')
neutral='neutral' in args
stem='Sniper_A' if neutral else 'Sniper';suffix='A_' if neutral else ''
for key,value in dict(Sun='edaa4b',Palm='efb469',Cheek='d48a31',Hair='3f3224',Roots='2b241d',Olive='716442',Moss='5c583c',Reed='94815a',Khaki='a18b60',Lichen='b19b70',Cord='726449',Seam='504731',Fold='64593f',Coffee='473929',Web='534933',Harness='494432',Clasp='383629',Belt='3f392a',Glove='50473a',Cuff='625744',Boot='695f45',Toe='827658',Sole='403b2e',Rubber='2e2b25',Brown='77583b',Liner='28251f',Stitch='c2ac7b',Bone='f7edd0',Charcoal='343330',Pitch='141613',Band='493b2f').items():mat(key,value,.87)
for key,c,rough,metal in [('Eye','0f0d0a',.48,0),('Glass','493d30',.34,.13),('Edge','544c3d',.4,.28),('Black','282724',.6,.21),('Plate','444641',.48,.42),('Alloy','78786a',.44,.53),('Brass','a18b56',.51,.5),('Steel','60625d',.51,.43),('Ink','252723',.48,.38),('Amber','967340',.65,.15)]:mat(key,c,rough,metal)
mat('Canvas','83734f',.96,0,'Sage.png');mat('Cotton','958365',.91,0,'Dust.png')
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
if not neutral:
    prop=parts['Miniature']
    prop.rotation_euler.z=radians(-5.3)
    prop.rotation_euler.y=radians(5.9)
    prop.location+=V((.043,-.104,-.017))
for ob in objects:
    if ob.data.materials[0].name in ('Cotton','Canvas'):clothuv(ob,51 if ob.data.materials[0].name=='Canvas' else 40)
