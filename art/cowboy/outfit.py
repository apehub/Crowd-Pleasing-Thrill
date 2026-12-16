# Chambray under-shirt with separately bound leather vest panels.
part('Vest','衬衣与滚边背心',(0,0,32))
lathe('Shirt',[(26,13.8,9.56),(30.4,14.41,10.54),(34,14.94,10.76),(38.77,16.51,11.93),(43.45,16.4,11.63),(47.02,14.17,10.17),(49.75,10.66,8.69),(52,8.91,8.52)],'Tunic',28,2.46)
rows=[(24.44,16.84,12.4,.23),(25.32,17.41,12.64,.21),(27.6,17.1,12.51,.23),(32.5,16.67,12.31,.23),(37.24,17.56,12.98,.32),(41.8,18.01,12.76,.51),(45.19,17.38,12.18,.63),(47.72,14.08,11.13,.63),(48.86,11.8,9.86,.68)]
def panel(v,t,j):
    z,w,d,gap=rows[j];p=gap+(2*pi-2*gap)*t
    k=(abs(sin(p))**2.54+abs(cos(p))**2.54)**(-1/2.54)
    return V(((w-v)*sin(p)*k,-(d-v)*cos(p)*k,z-2.24*max(0,cos(p))**4*exp(-j*.79)))
n=40;m=n+1;sz=len(rows)*m;fs=[]
vs=[panel(v,i/n,j) for v in (0,1.68) for j in range(len(rows)) for i in range(m)]
for j in range(len(rows)-1):
    for i in range(n):
        a=j*m+i;fs.append((a,a+1,a+1+m,a+m))
fs.extend([tuple(a+sz for a in f[::-1]) for f in list(fs)])
perimeter=[*range(n),*range(n,sz-m,m),*range(sz-1,sz-m,-1),*range(sz-m,0,-m)]
for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):fs.append((a,b,b+sz,a+sz))
o=mesh('Cutaway vest',vs,fs,'Vest');o.data.materials.append(M['Belt']);o.data.materials.append(M['Burnish'])
for f in o.data.polygons:
    if f.index%40 in [0,39] or f.index>=320:f.material_index=1
    elif f.index>=200:f.material_index=2
for s in (-1,1):
    sweep('Lapels',[(s*10.18,-7.65,46.62,2.54,1.29),(s*9.14,-10.19,43.77,2.76,1),(s*7.74,-11.67,40.39,2.64,1.06),(s*5.25,-12.29,36.48,1.54,.92),(s*4.07,-12.07,34.23,.43,.41)],'Leather',n=10,power=3.7)
    box('Welt pocket',(s*10.91,-10.6,34.18),(7.01,1.69,3.9),'Burnish',.52,29*s)
    box('Pocket binding',(s*11.04,-11.24,35.76),(7.32,1.18,.94),'Belt',.28,29*s)
    stud((s*11.31,-11.72,34.41),(s*.42,-.91,0),.67)
    wire('Back yoke',[(s*14.6,6.4,43.68),(s*11.34,10.69,40.21),(s*6.08,12.31,41.14),(0,12.76,39.14)],.43,'Ochre')
for z,y in [(32.3,-10.68),(36.15,-11.44),(39.83,-11.83)]:stud((0,y,z),(0,-1,0),.67,'Nickel')

part('Belt','椭圆带扣与腰包',(0,0,29))
lathe('Waist belt',[(25.1,16.97,12.71),(25.53,18.42,13.21),(26.2,18.47,13.28),(30.87,17.91,13.11),(31.41,17.77,13.07),(31.73,16.38,12.47)],'Leather',32,2.62)
for z in (25.7,30.95):
    w=18.51 if z<29 else 18.06
    lathe('Belt edge',[(z-.32,w-.61,12.91),(z-.15,w,13.46),(z+.17,w,13.46),(z+.28,w-.44,13)],'Cinnamon',32,2.62)
# Three layers give the buckle a visible raised oval rim and inset.
for y,w,h,key in [(-13.22,6.39,4.45,'Bronze'),(-13.98,6.04,4.11,'Gold'),(-14.57,4.71,2.92,'Belt'),(-14.89,3.92,2.26,'Burnish')]:
    oval('Western buckle',(0,y,28.44),(w,.84,h),key,24)
for s in [-1,1]:
    box('Belt keeper',(s*7.71,-12.68,28.53),(1.86,1.69,6.87),'Belt',.39,s*14)
    if s<0:
        box('Pouch',(-16.11,5.81,24.1),(5.84,10.18,13.92),'Belt',1.22,-13)
        box('Pouch flap',(-16.49,5.3,28.03),(6.5,10.34,4.82),'Burnish',.82,-13)
        stud((-19.77,5.93,27.29),(-.97,-.24,0),.94)
    for i in range(2):
        theta=(.63+i*.21)*s
        k=(abs(sin(theta))**2.62+abs(cos(theta))**2.62)**(-1/2.62)
        stud((18.32*k*sin(theta),-13.18*k*cos(theta),28.46),(sin(theta),-cos(theta),0),.83,'Nickel')

# Screen-right in the portrait, below the raised glove. Keep the leatherwork
# separate from the belt so the whole accessory can be selected in the viewer.
part('Holster','右侧皮枪套',(15,-8,28))
box('Hanger',(14.86,-9.09,27.18),(5.48,3.77,8.82),'Leather',.72,25)
box('Hanger turn',(14.54,-10.51,29.24),(5.91,2.47,5.02),'Saddle',.53,25)
stud((13.98,-11.66,29.15),(-.42,-.91,0),.86)

def leather(v,t,i):
    z=v.z; f=(27-z)/16
    return V(((17.35 if neutral else 18.85)+4.52*f+.972*v.x-.235*v.y,
              -13.54-(5.21 if neutral else 2.65)*f+.235*v.x+.972*v.y,
              z+.17*v.x+.29*v.y))

shell=lathe('Tooled leather',[(10.36,1.82,1.24),(10.84,2.75,1.99),(12.37,3.36,2.41),
    (17.04,4.12,2.98),(20.44,5.02,3.38),(23.61,6.02,3.86),
    (26.23,6.45,4.12),(26.8,6.39,4.11),(27.01,5.92,3.74),
    (26.83,5.32,3.11),(26.02,5.09,3.04),(23.04,4.69,2.59),(21.32,3.94,2.16)],
    'Leather',32,2.47,leather)
shell.data.materials.append(M['Lining']);shell.data.materials.append(M['Ochre'])
for f in shell.data.polygons:
    if f.index>=9*32 and f.index!=12*32:f.material_index=1
    elif 7*32<=f.index<9*32:f.material_index=2

def trim(t,w,h,z):
    k=(abs(sin(t))**2.47+abs(cos(t))**2.47)**(-1/2.47)
    return leather(V((w*sin(t)*k,-h*cos(t)*k,z)),t,0)
annulus('Mouth binding',[(6.05,3.83,25.56),(6.56,4.24,25.63),(6.74,4.39,26.67),
    (6.5,4.26,27.03),(5.68,3.6,27.09),(5.64,3.55,26.64)],trim,'Cinnamon',32)
annulus('Chestnut band',[(4.31,2.94,19.53),(5.09,3.54,19.59),(5.94,3.93,22.19),
    (5.95,3.89,22.53),(5.21,3.34,22.53)],trim,'Burnish',32)
for t in (-1.08,1.08):
    points=[trim(t,w,h,z) for z,w,h in [(11,2.93,2.18),(12.4,3.41,2.52),(17,4.21,3.04),
        (20.45,5.13,3.48),(23.64,6.13,3.96),(26.02,6.51,4.21)]]
    wire('Edge piping',points,.21,'Ochre',(1,0,0))
normal=V((.15,-.96,.21)).normalized()
stud(trim(-.51,5.56,3.79,21.1),normal,1.63,'Brass')
stud(trim(-.51,5.56,3.79,21.1)+normal*.69,normal,.87,'Bronze')
stud(trim(-.51,3.77,2.77,14.95),normal,.72,'Brass')

part('Legs','裤腰与牛仔裤',(0,0,26))
lathe('Seat',[(19.54,11.3,7.4),(21.3,15.91,10.27),(24,16.76,11.86),(28.54,14.53,10.79)],'Pants',24,2.56)
for s in (-1,1):
    ankle=12.54*s if neutral else (17.64 if s>0 else -13.41)
    lathe('Trouser leg',[(12,7.66,7.72,ankle,0),(16.16,8.68,8.98,ankle,-.41),(18.84,9.73,9.91,ankle*.94,-.68),(20.64,9.46,9.82,ankle*.89,-.92),(22.56,10.03,10.52,ankle*.78,-.7),(25.68,9.08,9.72,s*9.48,0),(28.98,8.12,8.06,s*8.69,0)],'Pants',20,2.54,lambda v,t,j:v+V((0,0,.61*sin(2*t+j*1.38))))

for s,side,label in [(1,'.L','左'),(-1,'.R','右')]:
    ankle=12.54*s if neutral else (17.64 if s>0 else -13.41)
    toe=radians(0 if neutral else (12 if s<0 else 23))
    def bootpos(x,y,z):return V((ankle+x*cos(toe)-y*sin(toe),x*sin(toe)+y*cos(toe),z))
    def shoe(name,rows,c,p=2.72,n=20,scallop=False):
        return lathe(name,rows,c,n,p,lambda v,t,i:bootpos(v.x,v.y,v.z+(1.21*(sin(t)**2-.5) if scallop else 0)),True)
    def detail(name,xyz,size,c,rad=.2):return box(name,bootpos(*xyz),size,c,rad,toe*180/pi)
    part('Boot'+side,label+'高筒靴',bootpos(0,0,12))
    shoe('Heel block',[(0,8.36,5.87,0,4.45),(.41,8.88,6.25,0,4.45),(2.91,9.51,6.71,0,3.92)],'Rubber',3.11)
    shoe('Forefoot',[(0,8.71,8.12,0,-10.14),(.33,9.3,8.27,0,-10.14),(1.82,9.98,8.48,0,-10.17),(2.16,9.68,8.21,0,-10.17)],'Rubber',2.88)
    shoe('Welt',[(1.51,9.81,14.61,0,-4.23),(2.16,10.26,14.87,0,-4.23),(3.55,10.22,14.79,0,-4.23),(4.2,9.94,14.48,0,-4.23)],'Heel',2.81)
    shoe('Saddle leather',[(3.62,9.88,14.68,0,-4.24),(5.41,9.94,14.56,0,-4.05),(7.35,9.83,14.08,0,-3.66),(8.8,9.66,13.49,0,-3.1),(10.15,9.13,11.8,0,-1.98),(11.7,8.91,10.11,0,-.56),(13.62,8.88,9.65),(17.68,9.57,9.95),(19.57,9.7,9.94)],'Boot',2.62)
    shoe('Toe cap',[(3.87,8.77,5.97,0,-12.89),(4.52,9.27,6.22,0,-12.73),(6.49,9.26,6.01,0,-12.46),(8.04,8.84,5.66,0,-11.61),(9.17,8.19,5.18,0,-10.47),(9.58,6.87,4.13,0,-9.61)],'Toe',2.68)
    shoe('Scalloped cuff',[(16.38,9.24,9.76),(16.92,9.9,10.29),(19.75,10.08,10.43),(20.63,9.58,10.14),(20.67,8.92,9.32)],'Burnish',2.51,24,True)
    shoe('Ankle strap',[(10.13,9.08,11.46,0,-1.96),(10.59,9.73,11.49,0,-1.91),(12.28,9.65,10.33,0,-.65),(12.67,8.85,9.88,0,-.42)],'Belt',2.61)
    for j in (-1,1):
        wire('V stitching',[bootpos(j*x,y,z) for x,y,z in [(0,-10.15,13.83),(2.17,-9.97,15.55),(5.36,-9.18,15.04),(8.28,-6.55,16.93)]],.31,'Thread')
    detail('Pull tab',(s*9.7,1.13,19.21),(1.67,3.1,5.81),'Saddle',.57)
    detail('Heel guard',(0,9.79,8.54),(6.56,1.69,8.92),'Heel',.72)
    stud(bootpos(9.49*s,-.6,11.59),(s*cos(toe),s*sin(toe),0),1.79,'Brass')
