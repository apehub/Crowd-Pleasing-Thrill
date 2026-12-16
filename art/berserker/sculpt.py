"""Berserker. Blender 5.2, centimetre profiles, front -Y. See studio.py for export."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec(compile((src/'forms.py').read_text('utf8'),'forms.py','exec'))
neutral='neutral' in args
stem='Berserker_A' if neutral else 'Berserker';suffix='A_' if neutral else ''
mat('Face','e7b05e',.9,0,'Frown.png');mat('Garnet','922e24',.92,0,'Garnet.png')
for k,c in {'Skin':'e5ab59','Ear':'b97937','Sienna':'9e3f29','Russet':'8a3020','DeepRed':'6a251a','Fire':'ad4933','Red':'943527','Edge':'a54431','Bloodstone':'632117','Charcoal':'32291e','Hide':'634422','Lining':'281f19','Glove':'4b402f','Palm':'35291d','Leather':'724526','Walnut':'503019','Saddle':'81532a','Braid':'a07443','Boot':'5c4636','Rubber':'2c261f','Heel':'423225','Soot':'27231c','Wrap':'8b6e4f','Band':'995e39','Cork':'ba8653','Wood':'866049','Grain':'62422a'}.items():mat(k,c,.84)
for k,c,r,m in [('Gunmetal','736c61',.62,.32),('Steel','999489',.56,.37),('Iron','514e46',.71,.25),('Smoke','46423b',.7,.29),('Brass','be9056',.57,.38),('Stud','c2b8a3',.55,.38)]:mat(k,c,r,m)

def wire(name,ps,r,c,axis=(0,0,1),n=8):
    return sweep(name,[(*p,r,r) for p in ps],c,axis,n)

def oval(name,centre,size,c,n=16,tilt=0):
    x,y,z=size;rot=Matrix.Rotation(radians(tilt),3,'Y')
    return lathe(name,[(z*sin(i*pi/10),x*cos(i*pi/10),y*cos(i*pi/10)) for i in [-4.92,-4,-3,-2,-1,0,1,2,3,4,4.92]],c,n,2.17,lambda v,t,j:V(centre)+rot@v)

def stud(centre,norm,r=1,c='Stud'):
    d=V(norm).normalized();h=(1,0,0) if abs(d.x)<.87 else (0,1,0)
    return sweep('Rivet',[(*(V(centre)+hgt*r*d),w*r,w*r) for hgt,w in [(-.62,.74),(-.1,1),(.26,.96),(.55,.58)]],c,h,8)

M['Belt']=M['Walnut']
part('Head','脸、斜眉与耳朵',(0,0,49))
lathe('Shaven head',[(45,9.1,8.2),(46,14.77,13.2),(48.33,17.79,15.88),(51,19.15,17.55),(55,20.22,18.61),(60.51,20.52,19.22),(64.57,20.39,19.11),(68.4,19.92,18.73),(71.37,18.83,17.56),(74.2,17.08,16.19),(76.7,14.21,13.8),(79.13,10.92,10.39),(81,5.9,5.2)],'Face',56,2.42,printed=lambda z:(z-45)/36)
for s in [-1,1]:
    normal=V((.79*s,-.61,0));side=V((.61*s,.79,0));centre=V((s*20.36,-.92,58.94))
    def pinna(v,t,i):return centre+normal*v.z+side*(v.x+.25*v.y)+V((0,0,v.y))
    ear=lathe('Cupped ear',[(-2.91,1.9,3.3),(-.94,3.74,5.45),(.68,3.97,5.74),(1.73,3.55,5.16),(2.14,2.54,3.63),(1.47,2.13,3.17),(.67,1.35,2.15)],'Skin',18,2.3,pinna)
    ear.data.materials.append(M['Ear'])
    for f in ear.data.polygons:
        if f.index>=90:f.material_index=1

part('Crest','赤褐色尖发冠',(0,0,75))
# Narrow V-shaped hairline; broad swept chevron facets meet the shaven temples.
lathe('Widows peak',[(72.24,1.03,1.36,0,-17.66),(73.85,4.4,3.49,0,-15.39),(76.57,8.44,9.72,0,-8.46),(78.6,11.86,16.45,0,-.54),(80.4,12.9,15.2,0,-.19),(82.84,11.61,13.34,0,-.17),(85,6.61,7.53)],'DeepRed',16,2.22,smooth=False)
# The tall forelock leans back, the outer locks get shorter as they reach the nape.
peaks=[(0,-8,-1.8,0,100,8.88,9.25,'Sienna'),(-5.1,-6.95,-12.78,-6.43,89.47,6.76,8.01,'Russet'),(4.62,-5.52,9.53,-3.84,90.83,6.18,8.11,'Russet'),(7.5,3.1,13.71,11.9,85.63,6.67,9.67,'Sienna'),(-6.8,4.5,-12.45,13.9,85.9,7.28,9.32,'Russet'),(0,6.9,1,16.5,91.24,8.61,8.53,'Russet'),(8.7,8.71,14.74,18.59,76.88,5.47,6.74,'Russet'),(-8.7,8.71,-14.74,18.59,76.88,5.47,6.74,'DeepRed'),(0,13,0,24,76,10,6.75,'DeepRed')]
for i,(x,y,tx,ty,top,w,d,shade) in enumerate(peaks):
    base=74.71 if i<6 else 68
    rows=[(base+(top-base)*h,w*r,d*r,x+(tx-x)*a,y+(ty-y)*a) for h,r,a in [(0,.73,0),(.21,1,.09),(.5,.77,.38),(.81,.34,.76),(1,.033,1)]]
    o=lathe('Flame %02d'%i,rows,shade,8,2.24,smooth=False)
    if i not in (3,8):bevel(o,.123,1)
    o.data.materials.append(M['Fire' if i<5 else 'Russet']);o.data.materials.append(M['DeepRed'])
    for f in o.data.polygons:
        if f.index%8 in (4,5) and i<5:f.material_index=1
        if f.index%8 in (0,7):f.material_index=2

part('Scarf','暗红遮面巾',(0,0,49))
# The hem falls into a V at the front and rises beneath the ears. A small bias
# in the ribs carries the tension from the nose to the knot on the far side.
def wrap(v,t,i):
    u=(v.z-42)/14;front=max(0,cos(t))
    v.z+=3.1*(1-u)-5.16*(1-u)*front**5+1.47*u*front**5+.64*sin(2*t+u*2)+.7*sin(t-.64*u)-1.3-1.1*u
    v.y-=1.95*front**3*(1-u);v.x+=.38*sin(3*t+u)*sin(t)
    return v
rows=[(42,12.73,14.2),(42.4,14.3,16.57),(43.63,15.66,17.17),(45.65,16.78,17.43),(46.28,17.16,17.37),(47.62,18.42,18.7),(49.21,19.55,19.68),(50,19.71,19.17),(50.91,20.13,19.86),(53.4,20.74,20.06),(54.31,20.92,19.98),(55.04,21.12,20.24),(55.67,20.97,20.13),(56,20.37,19.65),(55.69,18.97,18.36)]
lathe('Face wrap',rows,'Garnet',48,2.47,wrap,printed=lambda z:(z-42)/14)
lathe('Collar',[(40,12.77,10.4),(40.9,15.77,12.64),(43.24,16.74,14.12),(45.08,16.66,14.73),(47.53,14.65,12.51)],'Bloodstone',28,2.31,lambda v,t,i:v+V((0,0,1.16*sin(2*t)-1.61*cos(t))))
part('Knot','布结与飘带',(14,13,52))
oval('Knot',(15.55,13.09,51.37),(4.38,4.78,4.73),'Bloodstone',16,23)
sweep('Upper tail',[(15.3,13.8,51.54,2.32,1.24),(17.9,16.22,51.21,3.47,1.79),(20.16,18.5,50.45,3.54,1.28),(22.43,19.87,50.01,2.53,1.05),(25.39,21.86,51.13,.22,.42)],'Red',(0,0,1),10,3.46)
sweep('Lower tail',[(15.94,15.76,50.68,2.32,1.38),(17.42,18.5,48.97,3.43,1.62),(19.74,20.77,45.78,3.61,1.47),(21.12,21.66,43.1,2.14,.92),(23.93,22.78,41.95,.32,.36)],'Russet',(0,0,1),10,3.36)

if not neutral:
    for node in parts.values():node.location.x+=.001
    parts['Knot'].location-=V((.031,.009,.012))
for component in ['body.py','boots.py']+([] if neutral else ['relic.py']):
    exec(compile((src/component).read_text('utf8'),component,'exec'))
