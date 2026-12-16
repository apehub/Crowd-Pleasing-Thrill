"""Cowboy, right-handed centimetre coordinates, front -Y. Use studio.py to export."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec(compile((src/'forms.py').read_text('utf8'),'forms.py','exec'))
neutral='neutral' in args
stem='Cowboy_A' if neutral else 'Cowboy';suffix='A_' if neutral else ''
mat('Complexion','dd9e4d',.89,0,'Dusk.png');mat('Felt','916034',.96,0,'Felt.png');mat('Madder','942f21',.94,0,'Bandana.png')
for key,c in {'Skin':'e9ac5e','Ear':'b87534','Hair':'47301d','Roots':'321e12','Lock':'53331b','Shade':'59371e','Saddle':'895328','Ochre':'ac7948','Cinnamon':'a66e39','Leather':'59381f','Burnish':'76502c','Belt':'462f20','Binding':'3b2c1e','Thread':'c99b5e','Hem':'80271b','Brick':'943221','Garnet':'682017','Yoke':'c7af7a','Tunic':'968566','Vest':'5b4930','Pants':'4a4135','Chocolate':'35271e','Lining':'261d16','Glove':'60432a','Palm':'473224','Cuff':'785131','Boot':'65482e','Toe':'816143','Heel':'4c3425','Rubber':'2d241a','Wrap':'865e37'}.items():mat(key,c,.85)
for k,c,r,m in [('Brass','ce9442',.55,.4),('Highlight','f2bb59',.48,.32),('Gold','efac40',.51,.38),('Bronze','976122',.63,.39),('Nickel','9d9584',.56,.38),('Smoke','403e38',.72,.27),('Iron','635e51',.65,.3),('Gunmetal','565651',.56,.37)]:mat(k,c,r,m)

def wire(name,ps,r,c,axis=(0,0,1),n=8):
    return sweep(name,[(*p,r,r) for p in ps],c,axis,n)

def oval(name,centre,size,c,n=16,tilt=0):
    x,y,z=size;rot=Matrix.Rotation(radians(tilt),3,'Y')
    return lathe(name,[(z*sin(i*pi/10),x*cos(i*pi/10),y*cos(i*pi/10)) for i in [-4.9,-4,-3,-2,-1,0,1,2,3,4,4.9]],c,n,2.17,lambda v,t,j:V(centre)+rot@v)

def stud(centre,norm,r=1,c='Brass'):
    d=V(norm).normalized();h=(1,0,0) if abs(d.x)<.87 else (0,1,0)
    return sweep('Concho',[(*(V(centre)+hgt*r*d),w*r,w*r) for hgt,w in [(-.61,.76),(-.12,1),(.2,.98),(.51,.61)]],c,h,10)

def annulus(name,rings,fn,shade,n=60,section=None):
    vs=[];fs=[]
    for j,row in enumerate(rings):
        for i in range(n):
            t=2*pi*(i/n-.5);vs.append(fn(t,*row));a=j*n+i;b=j*n+(i+1)%n
            fs.append((a,b,(b+n)%(n*len(rings)),(a+n)%(n*len(rings))))
    o=mesh(name,vs,fs,shade)
    if section:
        for c,indices in section:
            o.data.materials.append(M[c]);idx=len(o.data.materials)-1
            for f in o.data.polygons:
                if f.index//n in indices:f.material_index=idx
    return o

part('Head','脸与耳朵',(0,0,51))
lathe('Face',[(47,8,7.2),(48,14.91,12.51),(50.25,18.61,15.22),(53,20.65,17.46),(56.8,21.8,19.38),(61,21.99,20.02),(66.1,21.99,20.23),(70.1,21.9,20.16),(73.56,21.1,19.49),(76.2,19.74,18.07),(78.55,16.41,15.62),(81,11,10.5)],'Complexion',48,2.52,printed=lambda z:(z-47)/34)
for s in (-1,1):
    normal=V((.76*s,-.65,0));side=V((.65*s,.76,0));centre=V((s*22.42,-2,63.91))
    def earshape(v,t,i):return centre+normal*v.z+side*(v.x+.24*v.y)+V((0,0,v.y))
    o=lathe('Ear',[(-2.91,2,3.3),(-.77,4,5.41),(.81,4.32,5.79),(1.74,3.48,5.09),(2.12,2.57,3.7),(1.36,2.04,3.21),(.74,1.29,2.1)],'Skin',18,2.3,earshape)
    o.data.materials.append(M['Ear'])
    for f in o.data.polygons:
        if f.index>=90:f.material_index=1

part('Hair','栗色短发与鬓角',(0,0,70))
# A continuous scalp rising across the forehead and notched behind each ear.
def hairline(t):
    u=abs(t);keys=[(0,72.05),(.48,73.16),(.73,72.19),(.98,68.32),(1.18,66.44),(1.39,69.27),(1.66,68.23),(1.82,60.3),(2.2,56.04),(pi,54.6)]
    for (a,h),(b,k) in zip(keys,keys[1:]):
        if u<=b:return h+(k-h)*(u-a)/(b-a)
    return 55
n=56;vs=[];fs=[]
for j,(f,inset) in enumerate([(0,3.06),(.009,.85),(.048,.01),(.19,0),(.35,0),(.5,0),(.68,0),(.82,0),(.94,0),(.993,0)]):
    for i in range(n):
        t=2*pi*(i/n-.5);z=hairline(t)*(1-f)+83.19*f
        k=max(.001,1-(max(0,z-67)/16.23)**2.26)**.5/(abs(sin(t))**2.48+abs(cos(t))**2.48)**(1/2.48)
        d=.22*cos(12*t+.98*f)-inset;vs.append(((23.13+d)*sin(t)*k,-(21.58+d)*cos(t)*k+1.19,z))
        if j:
            a=(j-1)*n+i;b=(j-1)*n+(i+1)%n;fs.append((a,b,b+n,a+n))
vs.append((0,0,67));fs.extend((i,(i+1)%n,len(vs)-1) for i in range(n));fs.append(tuple(range(len(vs)-1-n,len(vs)-1)))
mesh('Scalp',vs,fs,'Hair')
for s in (-1,1):
    lathe('Sideburn',[(56.36,.87,.74,s*19.85,-10.89),(58.07,2.34,2.06,s*20.19,-10.28),(64,2.75,4.05,s*20.74,-9.64),(69,3.31,5.1,s*20.46,-9.61),(74,2.74,4.46,s*18.7,-8.46)],'Roots',12,2.73)
    for j,(x,y) in enumerate([(19.3,9.9),(13.96,16.55),(6,20.57)]):
        lathe('Nape curl',[(53+j%2,.48,.5,s*x,y-1.4),(56.9,4.18,3.28,s*x,y),(62.36,4.93,4.01,s*x,y-.5),(69.45,4.25,3.33,s*x*.87,y-1.57)],'Hair' if j!=1 else 'Lock',10,2.26)

part('Hat','卷檐牛仔帽',(0,0,75))
# A continuous rolled brim. The sides rise and turn in; the front dips above the eyes.
def brim(t,r,offset):
    sx=sin(t);sy=-cos(t);edge=abs(sx)**3.35
    lift=edge*(.08*r+.92*r**5.2)
    # The inside and outside of the curl follow the same ordered radial profile.
    roll=abs(sx)**3*r*(1-r)*(15.2+5*max(0,-sx))
    x=(18.44+19.85*r+roll+1.08*r*max(0,-sx))*sx
    y=(17.93+14.37*r+2.3*r*max(0,-sx))*sy
    z=75.28+10.26*lift-1.61*r*cos(t)+.79*r*sin(2*t)+offset-3.35*edge*sin(pi*r)
    return V((x,y,z))
sections=[(0,-.48),(.26,-.59),(.56,-.62),(.77,-.66),(.9,-.71),(.96,-.74),(.993,-.57),(1,-.19),(1,.38),(.99,.74),(.956,.81),(.91,.57),(.75,.39),(.55,.32),(.27,.28),(0,.4)]
annulus('Curled brim',sections,brim,'Saddle',72,[('Shade',range(6)),('Ochre',range(6,10)),('Cinnamon',[10])])
# Front pinch, cattleman crease and a shallow trough in the top of the felt.
profile=[(73.76,18.52,18.7),(74.85,20.19,20.1),(77.14,19.3,19.14),(81,18.12,18.11),(85,17.44,17.46),(89,16.98,16.94),(94.65,16.01,16.31),(97.37,15.51,15.82),(98.95,14.22,14.71),(99.59,12.63,13.52),(99.56,10.17,12.48),(99.61,7.64,10.32),(99.63,4.94,8.14),(99.61,2.73,5.73),(99.57,1.02,3.14)]
def felt(v,t,i):
    pinch=exp(-((abs(t)-.72)/.34)**2)*max(0,min(1,(i-3)/4))*max(0,min(1,(12-i)/3))
    v.x*=1-.088*pinch;v.y+=2.53*pinch+.44
    groove=exp(-(v.x/5.03)**2)*(.69+.31*exp(-(v.y/12)**2))
    v.z-=max(0,min(1,(i-6)/3))*(4.17*groove+.67*cos(2*t)*max(0,1-(i-9)*.18))
    return v
lathe('Pinched crown',profile,'Felt',64,2.36,felt,printed=lambda z:min(1,(z-73.7)/26))
part('Band','帽带与包边',(0,0,77.4))
lathe('Hatband',[(75.26,19.99,20.11,0,.44),(75.67,20.39,20.24,0,.44),(76.54,20.29,20.1,0,.44),(80.93,18.92,18.94,0,.44),(81.59,18.79,18.61,0,.44),(81.78,17.86,17.99,0,.44)],'Binding',56,2.36)
for z,w in [(76.07,20.27),(81.15,18.84)]:
    lathe('Rolled leather',[(z-.27,w-.24,w-.21,0,.44),(z-.18,w+.21,w+.16,0,.44),(z+.23,w+.15,w+.08,0,.44),(z+.36,w-.36,w-.46,0,.44)],'Burnish',56,2.36)
for s in [-1,1]:
    for t in (.78,1.42,2.06,2.69):
        q=19.5/(abs(sin(t))**2.36+abs(cos(t))**2.36)**(1/2.36)
        stud((s*q*sin(t),.44-q*cos(t),78.82),(s*sin(t),-cos(t),.26),.74,'Bronze')
part('Star','五角星帽徽',(0,-19.45,84.33))
# Folded star: alternating ridges and valleys catch the light instead of a flat decal.
vs=[];fs=[]
for y in [0,1]:
    for i in range(10):
        t=2*pi*i/10;r=7.83 if i%2==0 else 3.69;z=r*cos(t)
        vs.append((r*sin(t),-20.17+.206*z+.037*(r*sin(t))**2*.43+1.18*y,84.33+z))
vs.extend([(0,-22.29,84.33),(0,-18.66,84.33)])
for i in range(10):
    j=(i+1)%10;fs.extend([(i,j,20),(j+10,i+10,21),(i,i+10,j+10,j)])
star=mesh('Faceted five point star',vs,fs,'Gold',False);star.data.materials.append(M['Highlight']);star.data.materials.append(M['Bronze'])
for f in star.data.polygons:
    if f.index%3:f.material_index=2
    elif f.index%6==0:f.material_index=1
bevel(star,.084,1)
# Mount the badge on the curved crown without burying the points in the band.
sweep('Star setting',[(0,-16.1,84.22,2.3,2.4),(0,-19.01,84.04,2.63,2.7),(0,-20.44,83.83,2.31,2.41)],'Bronze',n=12)
for name in ('Hat','Band','Star'):
    node=parts[name];pivot=V((0,0,.753));tilt=Matrix.Rotation(radians(-4.2),3,'Y')
    if name=='Star':
        tilt=tilt@Matrix.Rotation(radians(9.6),3,'Z')
        node.location.z+=.006
    node.rotation_euler=tilt.to_euler();node.location=pivot+tilt@(node.location-pivot)

part('Scarf','砖红三角面巾',(0,0,48))
# V at the sternum, a raised lip at the nose and two sloping folds towards the knot.
def wrap(v,t,j):
    u=(v.z-43)/16;front=max(0,cos(t))
    v.z+=2.43*(1-u)-7.13*(1-u)*front**5+1.87*u*front**5+.91*sin(2*t+u*2)+.48*sin(t-2*u)
    v.y-=1.74*front**3*(1-u);v.x+=.45*sin(3*t+u)*sin(t)
    return v
rows=[(43,12.7,14.8),(43.54,14.3,16.57),(44.63,16.26,17.53),(46,17.96,18.24),(47.28,18.13,18.27),(48.76,19.24,19.25),(50.21,20.24,20.46),(51.3,20.45,20.17),(52.33,21.27,20.52),(55.6,22.28,20.91),(56.44,22.41,20.71),(57.37,22.63,21.16),(58.66,22.54,21.22),(59,21.98,20.53),(58.67,20.14,18.94)]
lathe('Bandana',rows,'Madder',52,2.51,wrap,printed=lambda z:(z-43)/16)
lathe('Neck roll',[(41.1,13.77,11.42),(42.03,16.57,13.63),(44.88,17.33,15.14),(47.67,17.06,15.33),(49,15.53,14.47)],'Garnet',32,2.31,lambda v,t,i:v+V((0,0,1.37*sin(2*t)-1.53*cos(t))))
part('Knot','方巾结与双尾',(-14,13,53))
oval('Tie',(-15.24,13.6,52.67),(4.48,4.72,4.82),'Garnet',16,-21)
sweep('Short pennant',[(-15.49,14.44,53.11,2.83,1.68),(-17.04,17.4,54.62,3.82,1.49),(-18.8,19.14,55.56,3.28,1.18),(-21.54,20.18,56.69,.21,.31)],'Hem',(0,0,1),10,3.25)
sweep('Long pennant',[(-15.51,14.44,53.21,2.41,1.11),(-17.55,16.63,51.94,3.74,1.32),(-20.4,19.42,49.24,3.38,1.17),(-23.13,20.96,46.79,2.36,.82),(-24.37,21.5,45.33,.31,.24)],'Brick',(0,0,1),10,3.35)

if not neutral:
    for node in parts.values():node.location.x+=.015
    parts['Knot'].location+=V((.017,-.009,.013))
for file in ['outfit.py','arms.py']:
    exec(compile((src/file).read_text('utf8'),file,'exec'))
