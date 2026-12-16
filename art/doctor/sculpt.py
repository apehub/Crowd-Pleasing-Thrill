"""Field doctor. Use Blender 5.2 in background with studio.py. Front -Y, Z up."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec(compile((src/'forms.py').read_text('utf8'),'forms.py','exec'))
from math import atan2,sqrt
neutral='neutral' in args
stem='Doctor_A' if neutral else 'Doctor';suffix='A_' if neutral else ''
mat('Complexion','e2ad60',.93,0,'Eyes.png');mat('Wheat','cda954',.88,0,'Wheat.png')
for k,c in {'Skin':'e4ad5b','Blush':'c68545','Gold':'d0aa54','Flax':'ddbb69','Ochre':'b88d42','Honey':'b3863c','Roots':'855625','Tie':'503021','Horn':'36261c','Cream':'f0e6cd','Collar':'fcf4e1','Hem':'c9ba97','Shadow':'9d8f6d','Dress':'827452','Deep':'3b362b','Cloth':'d7c395','Red':'a33323','Brick':'7d281e','Glove':'59544c','Palm':'403b32','Piping':'777366','Belt':'59412a','Bark':'765133','Strap':'624027','Russet':'905e35','Tan':'af7f4b','Seam':'c89c66','Bag':'dec38e','BagEnd':'ba9c68','Rubber':'27241f','Heel':'4a3728','Boot':'614833','Cap':'706458','Sock':'dfccaa'}.items():mat(k,c,.87)
mat('Brass','b49558',.56,.46);mat('Steel','a39983',.54,.39);mat('Wire','392d20',.52,.23)

M.update(Saddle=M['Bark'],Wrap=M['Belt'],Walnut=M['Deep'],Soot=M['Rubber'])

def wire(name,ps,r,c,axis=(0,0,1),n=8):
    return sweep(name,[(*p,r,r) for p in ps],c,axis,n)

def oval(name,center,size,c,n=16,tilt=0):
    x,y,z=size;rot=Matrix.Rotation(radians(tilt),3,'Y')
    return lathe(name,[(z*sin(i*pi/10),x*cos(i*pi/10),y*cos(i*pi/10)) for i in [-4.93,-4,-3,-2,-1,0,1,2,3,4,4.93]],c,n,2.1,lambda v,t,j:V(center)+rot@v)

def loop(name,fn,r,c,n=40,k=8):
    vs=[];fs=[]
    for i in range(n):
        t=i*2*pi/n; p,a,b=fn(t)
        for j in range(k):
            q=j*2*pi/k;vs.append(p+r*(cos(q)*a+sin(q)*b))
            start=i*k;end=((i+1)%n)*k;l=(j+1)%k
            fs.append((start+j,start+l,end+l,end+j))
    return mesh(name,vs,fs,c)

part('Head','脸与耳朵',(0,0,51))
lathe('Face',[(49,8.6,9,0,-1),(49.6,15.6,14.6,0,-1.1),(51.15,19.91,17.8,0,-1.2),(53.3,22.62,19.85,0,-.92),(56.7,23.8,21.05,0,-.6),(60,24.33,21.45,0,-.35),(64,24.34,21.67,0,-.19),(68,24.21,21.67),(72.6,23.8,21.4),(76,23,20.78),(79,21,19.5),(82,18,16.6),(85,12.75,13.48)],'Complexion',56,2.55,printed=lambda z:(z-49)/36)
for s in (-1,1):
    front=V((.81*s,-.59,0));along=V((.59*s,.81,0));centre=V((24.7*s,-.3,63.1))
    def shape(v,t,i):return centre+front*v.z+along*(v.x+.19*v.y)+V((0,0,v.y))
    ear=lathe('Ear', [(-3.2,2.24,3.18),(-.75,4.31,6.11),(1.27,4.31,5.97),(2.3,3.64,5.2),(2.36,2.56,3.66),(1.42,2.19,3.31),(.85,1.13,2.02)],'Skin',20,2.1,shape)
    ear.data.materials.append(M['Blush'])
    for f in ear.data.polygons:
        if f.index>=100:f.material_index=1

part('Hair','斜分金发',(0,0,72))
# One continuous swept hair shell: border follows the brow, both ears and the nape.
edge=[(-pi,52.4),(-2.31,52.1),(-1.76,54),(-1.57,68.9),(-1.34,68.3),(-1.16,54.35),(-1.01,55.8),(-.91,68.95),(-.58,77.3),(-.59,71.12),(-.39,72.2),(.39,82.14),(.84,72.18),(.83,76.15),(1,69.4),(1.07,54.3),(1.24,57.1),(1.41,69.04),(1.64,69.1),(1.79,55.58),(2.25,52.48),(pi,52.4)]
# Resolve the narrow scallops into a single-valued rim rather than folded strips.
edge[9]=(-.53,71.12);edge[13]=(.91,75.14)
def border(t):
    for (q,z),(r,h) in zip(edge,edge[1:]):
        if q<=t<=r:return z+(h-z)*(t-q)/(r-q)
    return 52.4
angles=sorted(set([round(t,5) for t,z in edge[1:-1]]+[round(i*pi/38,5) for i in range(-38,38)]))
angles=[t for i,t in enumerate(angles) if i==0 or t-angles[i-1]>.019 or t in [round(v,5) for v,z in edge]]
# Crown cross-sections follow a superellipsoid; inner return ends inside the face.
def point(t,h,inset=0):
    z=border(t)*(1-h)+92.46*h
    phi=t+.0017*max(0,z-72)**1.45
    sx,sy=sin(phi),-cos(phi);k=(abs(sx)**2.36+abs(sy)**2.36)**(-1/2.36)
    shrink=max(.001,1-(max(0,z-67)/25.5)**2.32)**.5
    rib=.29*cos(t*11-3*h)+.18*cos(6*t-h*4)
    tuck=3.5*max(0,sy)**3*max(0,min(1,(66-z)/8))
    lift=max(0,(z-74)/18.5)**1.22
    return V(((27.05+rib-inset)*sx*k*shrink-2.6*lift,(25.3+rib-inset)*sy*k*shrink+1.64+1.47*h-tuck,z+3.1*lift))
rows=[(0,3.72),(.002,1.04),(.017,.33),(.055,0),(.131,0),(.22,0),(.34,0),(.5,0),(.64,0),(.76,0),(.865,0),(.935,0),(.98,0),(.999,0)]
count=len(angles);vs=[];fs=[];uv=[]
for j,(h,d) in enumerate(rows):
    for i,t in enumerate(angles):
        vs.append(point(t,h,d))
        if j==0:continue
        a=(j-1)*count+i;b=(j-1)*count+(i+1)%count;fs.append((a,b,b+count,a+count))
        u=t/(2*pi)+.5;v=angles[i+1]/(2*pi)+.5 if i+1<count else 1
        uv.append([(u,rows[j-1][0]),(v,rows[j-1][0]),(v,h),(u,h)])
# Fan the underside toward the interior, preserving the changing height of the hairline.
vs.append(V((0,1,69)));centre=len(vs)-1
for i in range(count):
    fs.append((i,(i+1)%count,centre));uv.append([(0,0)]*3)
fs.append(tuple(range(centre-count,centre)));uv.append([(.4,1)]*count)
cap=mesh('Swept cap',vs,fs,'Wheat',True,uv);cap.data.materials.append(M['Roots'])
for f in cap.data.polygons:
    if f.index<count or len(f.vertices)==3:f.material_index=1
for s in (-1,1):
    for j in range(3):
        x,y=[(19.6,13.7),(13,18.7),(4.6,20.77)][j]
        lathe('Gathered nape',[(50.6+j%2,.38,.36,s*(x-1.4),y),(53.14,3.74,3.35,s*x,y),(56.31,5.44,3.92,s*x,y-.35),(61.8,5.3,4.85,s*(x-.3),y-2.04),(69,3.6,3.46,s*x*.9,y-3.12)],'Honey',12,2.38)
part('Bun','发髻与发绳',(7.5,15.5,85))
axis=V((.32,.72,.75)).normalized();a=V((1,0,0));b=axis.cross(a).normalized();a=b.cross(axis);base=V((9.1,15.2,84.8))
def bun(v,t,i):
    curl=.42*cos(7*t-.68*i)+.14*sin(4*t)
    return base+axis*v.z+a*(v.x+curl*sin(t))+b*(v.y-curl*cos(t))
lathe('Hair elastic',[(-4.46,10.8,10.24),(-3.22,12.48,11.77),(-1.07,12.65,12.03),(.44,11.88,11.57),(1.4,10.98,10.28)],'Tie',36,2,lambda v,t,j:base+axis*v.z+a*v.x+b*v.y)
lathe('Chignon',[(.06,9.5,9.32),(1,12.32,11.82),(3.25,13.72,12.53),(6.08,13.94,12.77),(9.19,13.39,12.64),(12.3,11.55,10.54),(14.65,8.34,7.24),(15.62,5.34,4.78),(15.81,3.11,2.82),(15.2,1.23,1.39)],'Wheat',42,2.18,bun,printed=lambda z:z/16.2)

part('Glasses','圆框眼镜',(0,-19.8,64.35))
for s in [-1,1]:
    tilt=.19*s;across=V((cos(tilt),sin(tilt),0));up=V((0,0,1));normal=across.cross(up);c=V((s*8.89,-23.21,65.98))
    loop('Round rim',lambda t:(c+7.29*(cos(t)*across+sin(t)*up),cos(t)*across+sin(t)*up,normal),.78,'Horn',44,10)
    end=c+across*(s*7.47)
    wire('Temple arm',[end,(s*18.4,-21.64,66.32),(s*20.24,-20.46,66.87),(s*23.12,-16,67.55),(s*25.12,-10.64,67.89),(s*25.94,-4.82,67.77),(s*26,.8,67.15),(s*25.75,2.96,65.25)],.73,'Horn')
    oval('Hinge',end,(1.47,1.04,1.05),'Wire',12)
    oval('Pin',end+normal*.89,(.39,.36,.39),'Brass',10)
wire('Bridge',[(-1.84,-24.52,66.17),(-.75,-24.67,66.83),(0,-24.69,66.92),(.75,-24.67,66.83),(1.84,-24.52,66.17)],.83,'Horn')
# The portrait has a slight head cant; keep both eyes and the hinges on one plane.
if not neutral:
    pivot=V((0,0,.66)); cant=Matrix.Rotation(radians(-3.8),3,'Y')
    for group in parts.values():
        group.rotation_euler=cant.to_euler();group.location=pivot+cant@(group.location-pivot)
for component in ['outfit.py','boots.py','arms.py']:
    exec(compile((src/component).read_text('utf8'),component,'exec'))
