# Face and continuous radially fitted visor. World +Z is up.
part('Head','蜂蜜金面部',(0,0,64))
lathe('Cheeks',[(52.1,8,7),(52.7,14.3,12),(54,18.4,15.85),(56.2,20.52,18.44),(59,21.5,19.66),(63,21.86,20.14),(68,21.94,20.28),(72.6,21.91,20.15),(76,21.4,19.74),(80,19.36,18.12),(83.2,14.65,14),(84,9,8)],'Sun',56,2.63)
part('Curls','后脑短发与鬓角',(0,7,70))
def hair(v,t,j):
    v.z+=(1-j/8)**2*(11*cos(t)+2.3*cos(2*t)+1.3*sin(5*t));v.y+=.91;return v
lathe('Hairline',[(66,19.01,18),(66.4,21.87,19.81),(67.2,22.7,20.07),(69.4,22.81,20.17),(72.1,22.91,20.26),(76,22.46,20),(79,21.4,19),(83,17,16),(85,11,10)],'Hair',48,2.43,hair)
for s in (-1,1):
    oval('Side curl',(s*20,-9,65),(2.86,3.71,6.59),'Roots',16,2.8,8*s)
    for j,(x,y) in enumerate([(17,14.4),(10,19.1),(3.3,20.1)]):
        oval('Nape lock',(s*x,y,62.7+(1 if j==0 else 0)),(4.47,3.13,6.09),'Hair' if j%2==0 else 'Roots',14,2.38,-s*13)
# Glass carries dark eye graphics on its surface while the second pair sits on the face.
def glass_y(x):return -21.59*(1-abs(x/23.41)**2.42)**(1/2.42)
def face_y(x):return -20.28*(1-abs(x/21.94)**2.63)**(1/2.63)
def eyes(fn,z,offset):
    for s in [-1,1]:
        x=s*7.04
        def curve(v,t,j):
            v.x+=x;v.y+=fn(v.x)+offset;v.z+=z;return v
        lathe('Oval eye',[(4.4*sin(a*pi/12),2.61*cos(a*pi/12),.31*cos(a*pi/12)) for a in (-5.92,-5,-4,-3,-2,-1,0,1,2,3,4,5,5.92)],'Eye',24,2.26,curve)
part('Eyes','竖椭圆眼',(0,-20,66));eyes(face_y,66.82,-.06)
part('Visor','一体式烟茶风镜',(0,-18,66))
def visor(u,v,k,scale=1):
    x=(u*2-1)*19.3*scale*(1-.068*(abs(2*v-1)**4))
    a=abs(x/19.3);low=59.64+5.36*exp(-(x/4.08)**2)+2.54*a**7
    high=74.2-1.3*a**6
    z=66.8+(low*(1-v)+high*v-66.8)*scale
    return (x,glass_y(x)+k*1.55+.39*(2*v-1)**2+(.11 if scale>1 else 0),z)
quilt('Goggle surround',lambda u,v,k:visor(u,v,k,1.072),60,12,'Edge','Black')
quilt('Tea tint',visor,64,12,'Glass','Edge')
eyes(glass_y,66.82,-.08)
for s in (-1,1):
    box('Temple clasp',(s*19.53,-13.79,67.43),(2.9,4.77,7.32),'Black',.64,s*42)
    box('Visor elastic',(s*21.08,-7.11,67.66),(2.29,10.39,6.41),'Clasp',.56,s*13)
# Soft patrol cap with a raised top panel and curved bill.
part('Crown','迷彩帽冠与帽圈',(0,0,82))
cap=[(74.24,21.3,19.5),(74.61,23.48,21.4),(75.53,24.03,21.9),(78.68,23.96,21.84),(82.36,23.63,21.69),(88.37,22.71,20.67),(91.19,21.62,19.53),(93.65,19.19,17.14),(95.09,15.86,14.17),(96.11,10.8,9.94),(96.55,4.9,5.2),(96.58,1.4,1.5)]
def cotton(v,t,j):
    v.z+=.27*sin(3*t)*max(0,1-j/10)+.54*cos(t)*max(0,1-j/8)
    return v
lathe('Field cap',cap,'Canvas',72,2.52,cotton,printed=lambda z:.06+(z-74.24)/132)
for h,rx,ry in [(75.38,24.14,22.07),(81.69,23.82,21.94),(91.14,21.75,19.68)]:
    lathe('Bound seam',[(h-.3,rx-.35,ry-.3),(h-.17,rx+.11,ry+.11),(h+.15,rx+.13,ry+.11),(h+.34,rx-.33,ry-.4)],'Olive' if h<90 else 'Reed',72,2.52,lambda v,t,j:cotton(v,t,2 if h<80 else 4 if h<90 else 6))
for phi in (-2.38,-.79,.79,2.38):
    k=(abs(sin(phi))**2.52+abs(cos(phi))**2.52)**(-1/2.52)
    path=[cotton(V(((x+.09)*sin(phi)*k,-(y+.09)*cos(phi)*k,z)),phi,j) for j,(z,x,y) in enumerate(cap) if 2<=j<=9]
    line('Panel seam',path,.155,'Olive',(0,1,0))
part('Bill','双层弧形帽檐',(0,-18,76))
def brim(u,v,k):
    a=2*u-1;x=a*(21.3+1.51*v-.21*v**4)
    y=-8.01-9.52*(1-a*a)-v*(12.24+6.52*(1-a*a))-3.37*(1-a*a)*v
    z=78.25-3.73*a*a-1.09*v-.68*v*v-3.22*v*a*a+1.48*k
    return V((x,y,z))
quilt('Cambered bill',brim,48,12,'Canvas','Reed')
line('Brim binding',[brim(i/48,1,.48) for i in range(49)],.83,'Reed')
line('Pressed stitch',[brim(i/48,.896,1) for i in range(49)],.145,'Khaki')
# Ivory badge follows the sloping crown and sits above the seam.
part('Patch','象牙白骷髅徽记',(0,-21.6,86.3))
def badge(x,z):return -22.51+.164*(z-85)+.019*x*x
badgebase=[(-4,-.15),(-4.23,.63),(-4.09,1.98),(-3.58,3),(-2.51,3.91),(-1.25,4.42),(0,4.59),(1.25,4.42),(2.51,3.91),(3.58,3),(4.09,1.98),(4.23,.63),(4,-.15),(3.27,-1.04),(2.16,-1.55),(2.02,-2.27),(-2.02,-2.27),(-2.16,-1.55),(-3.27,-1.04)]
def icon(name,points,z0,thick,c):
    n=len(points);v=[(x,badge(x,z0+z)+k,z+z0) for k in [-.35,thick] for x,z in points]
    f=[tuple(range(n)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    bevel(mesh(name,v,f,c,False),.07,2)
icon('Skull patch',badgebase,86.14,1.21,'Bone')
for s in (-1,1):
    eye=oval('Printed eyelet',(s*1.61,badge(1.61,86.56)-.39,86.56),(.99,.31,1.37),'Seam',18)
    eye.rotation_euler.x=0
    for v in eye.data.vertices:v.co.y+=.164*(v.co.z-.0026)
    # Slant down toward the outside; sink the inside ends into the short teeth.
    box('Cross stitch',(s*1.98,-22.53,82.66),(4.81,2.38,.94),'Bone',.23,s*32,'Y')
    oval('Thread knot',(s*3.94,-22.89,81.43),(.66,.55,.68),'Bone',14)
    box('Upper stitch',(s*1.99,-22.78,83.06),(4.6,1.07,.85),'Bone',.23,-s*26,'Y')
    oval('Top knot',(s*3.92,-22.76,84.05),(.62,.53,.61),'Bone',14)
for x in [-1.16,0,1.16]:box('Short tooth',(x,-23,83.69),(.81,1.21,1.59),'Bone',.19)
# The padded headset is kept distinct from the textile clothing.
part('Bridge','软垫耳机头梁',(0,1,83))
def bridge(u,v,k):
    t=(u-.5)*pi;return ((27.57+2.27*k)*sin(t),-.83+(v-.5)*6.65,70.32+(26.59+2.27*k)*cos(t))
quilt('Band arch',bridge,56,3,'Band','Glove')
for side in (0,1):line('Edge welt',[bridge(i/52,side,.68) for i in range(53)],.38,'Cuff',(0,1,0))
for s in (-1,1):
    part('Phones'+('.R' if s<0 else '.L'),'右耳罩' if s<0 else '左耳罩',(s*25,0,65))
    def cup(name,rows,key):
        return lathe(name,rows,key,40,2.27,lambda v,t,j:(s*v.z,v.x-1.39,65.1+v.y))
    cup('Foam pad',[(20.5,6.45,7.8),(21.37,8.24,9.71),(23.12,9.03,10.42),(25.28,9.07,10.42),(26.18,8.12,9.28)],'Liner')
    cup('Housing',[(24.88,8.2,9.12),(25.23,9.21,10.19),(25.66,9.36,10.2),(28.39,9.23,10.01),(29.2,8.51,9.34),(29.44,7.89,8.98)],'Plate')
    cup('Seal',[(28.86,8.8,9.56),(29.26,8.93,9.58),(29.86,8.61,9.28),(30,7.82,8.41)],'Rubber')
    cup('Patina',[(29.41,7.71,8.63),(29.84,8.27,8.91),(30.72,8.24,8.8),(31.21,7.82,8.42),(31.72,6.48,7.32),(31.88,3.12,3.54)],'Reed')
    cup('Satin piping',[(29.44,8.36,9.02),(29.64,8.49,9.20),(29.96,8.51,9.17),(30.1,8.14,8.87)],'Alloy')
    box('Slider',(s*27.61,.1,76.88),(2.86,4.88,9),'Steel',.71,-s*8,'Y')
    box('Bridge socket',(s*25.82,.65,82.13),(4.38,7.38,4.95),'Web',.77,-s*23,'Y')
    pin((s*28.03,.61,81.91),(s,0,0),1.19,'Black')
    box('Ear socket',(s*27.48,7.28,65.56),(5.68,3.63,6.91),'Black',.71)
    box('Ear hinge',(s*26.88,-10.22,64.4),(4.72,2.1,3.24),'Steel',.59)
    if s==1:
        sweep('Drop tab',[(25.95,-10.32,64.55,2.27,1.07),(26.62,-11.48,60.02,2.19,1.2),(27.3,-13.41,54.22,2.85,1.3),(27.11,-14.26,52.56,2.22,1.01)],'Web',n=12,power=3.6)
        box('Tab end',(27.11,-14.19,53.41),(5.99,3.11,2.23),'Clasp',.64)
