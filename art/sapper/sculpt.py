"""08 | Sapper: modular figure in centimetres, facing -Y. Render via studio.py."""
from pathlib import Path
src=Path(__file__).resolve().parent
def load(name):
    path=src/(name+'.py');exec(compile(path.read_text(encoding='utf8'),str(path),'exec'),globals())
load('forms')
neutral='neutral' in args
stem='Sapper_A' if neutral else 'Sapper';suffix='A_' if neutral else ''
for key,value in dict(Sun='e6ad54',Ear='cc8542',Hair='493226',Roots='28221e',Rubber='282628',Linen='b18b5d',Work='6e5743',DarkLeather='48362d',Leather='72503c',Oak='875f42',Straw='8b6544',Selvedge='aa5038',Glove='3c3b39',Cuff='504d47',Pants='494541',Boot='4c4137',Toe='635e56',Sole='342e28',Charcoal='2c2c2b',RedTube='a24631',Oxide='6f3025').items():mat(key,value,.84)
for key,c,rough,metal in [('Eye','100e0e',.51,0),('Lens','303941',.34,.46),('Edge','48484a',.54,.4),('Bronze','805c38',.55,.52),('Brass','ae8a59',.47,.54),('Alloy','c8bea0',.46,.48),('Steel','797873',.51,.47),('Graphite','424344',.59,.29),('Ink','222224',.52,.32),('Ember','ec7127',.53,0),('Light','ffe68a',.49,0)]:mat(key,c,rough,metal)
for key,w in [('Light',1.65),('Ember',.44)]:
    node=M[key].node_tree.nodes.get('Principled BSDF');node.inputs['Emission Color'].default_value=M[key].diffuse_color;node.inputs['Emission Strength'].default_value=w
mat('HelmetPaint','4e5054',.48,.36,'Iron.png');mat('RedCloth','994332',.93,0,'Rust.png')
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
    # Pose the palm and its prop as one unit, after converting vertices to local space.
    for key in ('Glove.R','Orb'):
        parts[key].location += V((-.019,-.006,.002))
    parts['Orb'].rotation_euler.y=radians(-17)
    parts['Orb'].rotation_euler.x=radians(-9)
    for key in ('Glove.L','Spark'):
        parts[key].location += V((.004,-.004,.009))
for ob in objects:
    if ob.data.materials[0].name in ('RedCloth','HelmetPaint'):clothuv(ob,42)
