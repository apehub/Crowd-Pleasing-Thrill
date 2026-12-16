# The abbreviated barrel chest and wide stance leave room for the folded scarf.
part('Torso','躯干与皮背心',(0,0,27))
lathe('Chest',[(22.6,12,8.6),(26,14.8,9.34),(30.6,14.7,10.41),(35.8,16.8,11.7),(39.6,18.31,12.44),(43.48,18.55,12.51),(46.88,16.94,11.67),(49.17,11.81,9.7),(51.31,8,8.45)],'Skin',26,2.63)
lathe('Waistcoat',[(23.26,16.35,10.81),(25.68,16.74,11.77),(31,15.55,11.68),(34.33,16.54,11.96),(37.61,17.81,12.28)],'Hide',24,2.73,lambda v,t,j:v+V((0,0,(j/4)**3*(3.11-6.5*max(0,cos(t))**4))))
lathe('Breech seat',[(19.44,12.93,8.5),(21.37,16.83,10.42),(24,17.54,11.22),(27.8,16.47,10.27)],'Charcoal',22,2.7)
part('Harness','交叉胸带与铆钉',(0,0,38))
for s in (-1,1):
    sweep('Shoulder belt',[(s*2.5,-11.59,30,2,.62),(s*6.66,-11.92,35.18,2.13,.87),(s*11.46,-11.04,40.93,2.21,.93),(s*13.3,-8.08,45.21,2.48,1),(s*14.3,-2.34,47.35,2.51,.98),(s*13.71,5.57,46.74,2.44,.98),(s*12.05,9.92,42.73,2.22,.9),(s*7.36,11.64,37.68,2.25,.89),(s*2.82,11.74,31,2.16,.72)],'Lining',n=12,power=3.81)
    box('Iron loop',(s*10.37,-11.93,39.32),(5.17,1.63,3.03),'Steel',.34,-s*31,'Y')
    box('Leather insert',(s*10.37,-12.73,39.32),(3.62,.61,1.78),'Belt',.22,-s*31,'Y')
    for x,y,z in [(6.02,-12.76,34.4),(12.43,-11.26,42.32),(8.23,12.27,38.54)]:stud((x*s,y,z),(0,1 if y>0 else -1,0),.79,'Brass')
box('Back tab',(0,11.34,32.24),(9.8,2.53,6.96),'Leather',.96)
part('Belt','腰带与侧袋',(0,0,29))
lathe('Belt',[(25.68,16.98,11.5),(26.12,17.58,12.45),(30.65,16.75,12.28),(31.28,15.83,11.87)],'Walnut',28,2.65)
box('Clasp',(0,-12.82,28.49),(7.94,2.16,5.67),'Steel',.59)
box('Recess',(0,-13.76,28.49),(5.38,.61,3.32),'Lining',.29)
box('Pin',(1.18,-14.14,28.49),(3.21,.67,.97),'Stud',.22)
for s in (-1,1):
    box('Belt loop',(s*6.65,-12,28.43),(1.76,1.55,5.84),'Saddle',.34,12*s)
    box('Satchel',(s*16.37,4.84,25.22),(8.03,9.12,10.18),'Leather',1.1,-25*s)
    box('Flap',(s*16.74,4.88,27.63),(8.43,9.46,4.79),'Saddle',.92,-25*s)
    stud((s*21,4.85,26.85),(s,0,0),1,'Brass')
    box('Tasset',(s*12,-8.8,22.5),(7.9,2.94,8.58),'Leather',.83,34*s)
    box('Tasset cap',(s*12.32,-9.36,24.64),(8.22,2.73,3.34),'Saddle',.58,34*s)
    stud((s*13.03,-10.41,24.31),(.52*s,-.86,0),.83,'Brass')
# Paired shoulders have a flared lip, pieced front band and low, faceted bosses.
for s,side,label in [(1,'.L','左'),(-1,'.R','右')]:
    part('Arm'+side,label+'臂与肩甲',(16*s,0,42))
    shoulder=V((s*16.36,-.09,42.67))
    if neutral:
        elbow=V((s*23.78,-.86,34.24));wrist=V((s*28.25,-3.76,26.73))
    elif s<0:
        elbow=V((-15.92,-17.72,30.88));wrist=V((-12.14,-22.82,32.14))
    else:
        elbow=V((23.29,-15.58,29.62));wrist=V((13.47,-22.46,26.77))
    def tube(name,a,b,rows,material,axis=(0,1,0),n=16,p=2.21):
        return sweep(name,[(*a.lerp(b,h),w,d) for h,w,d in rows],material,axis,n,p)
    tube('Deltoid',shoulder,elbow,[(-.21,4.89,4.96),(-.04,7.98,7.84),(.19,8.24,8.11),(.49,7.76,7.51),(.72,7.64,7.42),(.98,6.79,6.61),(1.24,5.3,5.11),(1.32,3,3)],'Skin')
    tube('Arm band',shoulder,elbow,[(.62,7.4,7.25),(.68,7.97,7.76),(.81,7.67,7.56),(.86,7.1,7.09)],'Walnut')
    centre=V((s*17.6,-1.35,43.48));rot=Matrix.Rotation(radians(24*s),3,'Y')
    def plate(v,t,i):return centre+rot@v
    lathe('Shoulder lining',[(-3.02,8.24,8.5),(-2.38,9.54,9.83),(-.96,9.87,10.12),(1.24,9.3,9.53)],'Lining',16,2.51,plate)
    lathe('Iron trim',[(-1.24,9.66,9.85),(-.96,10.06,10.27),(.32,10.26,10.4),(.78,9.88,10.01)],'Steel',16,2.52,plate)
    lathe('Shoulder shell',[(.16,9.76,9.91),(1.65,9.48,9.54),(4.51,7.66,7.75),(6.78,4.15,4.28),(7.34,2.05,2.08)],'Iron',16,2.35,plate)
    for angle in [-1.04,0,1.04]:
        d=rot@V((s*cos(angle),sin(angle),.44)).normalized()
        stud(centre+rot@V((s*8.98*cos(angle),9.21*sin(angle),2.49)),d,1.32,'Stud')
    part('Guard'+side,label+'护臂与拳套',wrist)
    axis=V((0,1,0) if neutral else (0,0,1));d=(wrist-elbow).normalized();v=d.cross(axis).normalized();h=v.cross(d)
    tube('Bracer core',elbow,wrist,[(-.12,5.9,5.96),(.11,7.79,7.93),(.52,7.41,7.64),(.89,6.31,6.48),(1.18,5.21,5.44)],'Palm',axis)
    tube('Flared guard',elbow,wrist,[(.07,7.31,7.48),(.13,8.22,8.31),(.29,8.29,8.39),(.69,7.34,7.52),(.81,6.68,6.86)],'Gunmetal',axis,12,2.65)
    for a,b,w in [(.08,.2,8.58),(.76,.95,7.15)]:
        tube('Guard lip',elbow,wrist,[(a-.03,w-.66,w-.59),(a,w,w+.1),(b,w-.21,w-.17),(b+.03,w-.81,w-.7)],'Smoke',axis,14,2.62)
    mid=elbow.lerp(wrist,.46)
    for j in range(6):
        angle=j*pi/3;norm=h*cos(angle)+v*sin(angle)
        stud(mid+8.07*norm,norm,1.32)
    if neutral:
        exec(compile((src/'hands.py').read_text('utf8'),'hands.py','exec'))
    else:
        grip=V((-10.9,-26.62,32.31)) if s<0 else V((5.72,-25.87,23.63))
        tube('Palm',wrist,grip, [(-.22,4.32,4.34),(.2,5.73,5.38),(.81,6.06,5.76),(1.15,5.62,5.64),(1.36,4.06,4.04)],'Glove',axis,14,2.8)
        across=V((.75,0,-.66)).normalized();up=V((.66,0,.75)).normalized();fwd=V((0,-1,0))
        hand=grip+fwd*2.69
        for j in range(4):
            root=hand+across*((j-1.5)*2.52)
            sweep('Curled finger',[(*(root+fwd*y+up*z),r,r*1.29) for y,z,r in [(-1.58,3.28,1.48),(1.48,3.32,1.53),(3.39,2.07,1.51),(3.91,-.58,1.47),(3.31,-2.82,1.39),(1.85,-3.77,1.23),(.46,-3.85,.84)]],'Glove',across,10,2.43)
        sweep('Thumb',[(*(hand+across*(x*s)+fwd*y+up*z),r,1.15*r) for x,y,z,r in [(4.1,-2,1.8,2.34),(4.75,-.72,3.28,2.29),(3.46,1.35,4.35,2.01),(1.43,1.88,4.39,1.71),(.89,1.84,4.42,.74)]],'Palm',up,10)
