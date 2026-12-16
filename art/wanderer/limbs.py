# Two separate silhouettes: the road pose and the relaxed symmetric modelling pose.
for s,side,label in [(1,'.L','左'),(-1,'.R','右')]:
    part('Leg'+side,label+'裤腿',(s*10,0,26))
    ankle=s*(12.2 if neutral else 13.8)- (0 if neutral else 3.6)
    toe=radians(0 if neutral else (-24 if s<0 else -13))
    def bootpos(x,y,z):
        return V((ankle+x*cos(toe)-y*sin(toe),x*sin(toe)+y*cos(toe),z))
    def shoe(name,rows,c,p=2.9,n=20):
        return lathe(name,rows,c,n,p,lambda v,t,i:bootpos(*v))
    def detail(name,xyz,size,c,rad=.2):
        return box(name,bootpos(*xyz),size,c,rad,toe*180/pi)
    lathe('Breeches',[(12,7.62,7.44,ankle,0),(16,8.53,8.91,ankle,-.31),(18.92,9.49,9.73,ankle*.91,-.4),(20.5,9.24,9.67,ankle*.89,-.82),(22.76,9.87,10.45,ankle*.77,-.24),(26.8,8.85,9.51,s*9.37,0),(29.43,7.27,7.2,s*8.8,0)],'Saddle',20,2.4,lambda v,t,i:v+V((0,0,.71*sin(t*2+i*1.72))))
    for j in range(2):
        z=16.27+j*2.53
        shoe('Puttee',[(z-1,8.38,8.85),(z-.72,9.28,9.51),(z+.8,9.57,9.85),(z+1.3,8.45,8.91)],'Wrap' if j else 'Amber',2.47,18)
    part('Boot'+side,label+'旅行靴',bootpos(0,0,12))
    shoe('Outsole',[(0,9.1,13.74,0,-3.7),(.6,10.16,14.44,0,-3.7),(2.74,10.33,14.61,0,-3.7),(3.48,10.06,14.45,0,-3.7)],'Rubber',3.16)
    shoe('Stacked leather',[(2.78,10.23,14.45,0,-3.7),(3.11,10.54,14.72,0,-3.7),(4.14,10.44,14.6,0,-3.7),(4.6,9.93,14.23,0,-3.7)],'Heel',3.2)
    shoe('Oiled hide',[(4,10.1,14.45,0,-3.68),(5.98,10.08,14.43,0,-3.64),(8.12,9.81,13.82,0,-3.21),(9.42,9.39,13.08,0,-2.77),(10.11,8.93,11.6,0,-1.65),(11.32,8.68,9.81,0,-.65),(13.82,8.85,9.06),(16.28,8.28,8.52)],'Boot',2.96)
    # Curved toe reinforcement fades under the vamp towards the ankle.
    shoe('Waxed toe',[(3.97,9.48,6.04,0,-12.03),(4.6,9.78,6.54,0,-11.77),(6.69,9.76,6.16,0,-11.82),(8.17,9.36,5.91,0,-11.41),(9.36,8.91,5.54,0,-10.91),(10.01,7.7,4.32,0,-10.08),(10.23,5.41,3.91,0,-9.25)],'Cap',2.85)
    shoe('Gaiter',[(12.62,8.5,9.01),(13.3,9.51,9.73),(15.74,9.73,9.95),(16.3,9.15,9.68),(16.49,8.6,8.72)],'Heel',2.76)
    detail('Tongue',(0,-9.02,12.63),(10.8,3.35,6.69),'Saddle',1.06)
    for z,dy in [(10.86,-11.04),(13.27,-10.62)]:
        wire('Tie',[bootpos(x,dy+.066*x*x,z+.31*cos(x*.64)) for x in (-6,-4,0,4,6)],.52,'Wrap')
    detail('Clasp',(s*9.45,-1.52,14.42),(1.28,5.6,3.32),'Brass',.35)
    detail('Buckle insert',(s*10.09,-1.52,14.42),(.4,3.45,1.81),'Walnut',.14)
    detail('Heel tab',(0,9.91,10.16),(4.81,1.73,10.93),'Heel',.58)
    for j in [-1,0,1]:detail('Tread',(4.22*j,-18.07+.31*j*j,1.4),(2.6,.71,1.96),'Soot',.26)

    part('Arm'+side,label+'袖与缠布',(15*s,0,43))
    if neutral:
        shoulder=V((s*14.51,0,44.45));elbow=V((s*22.7,-.64,35.2));wrist=V((s*28.12,-3.74,27.9))
    elif s<0:
        shoulder=V((-15.44,-1.1,44.12));elbow=V((-21.1,-13.36,35.7));wrist=V((-9.12,-22.27,36.17))
    else:
        shoulder=V((15.1,-.5,44.4));elbow=V((21,-8.94,35.6));wrist=V((15.31,-18.68,36.5))
    def tube(name,a,b,rows,material,axis=(0,1,0)):
        return sweep(name,[(*a.lerp(b,h),w,d) for h,w,d in rows],material,axis,16,2.39)
    tube('Sleeve',shoulder,elbow,[(-.24,3.91,3.95),(0,6.5,6.31),(.26,7.09,7.3),(.51,6.52,6.42),(.73,6.88,6.77),(.93,6.6,6.31),(1.16,5.93,5.71),(1.27,3,3)],'Wrap')
    tube('Folded sleeve',shoulder,elbow,[(.49,6.36,6.3),(.54,7.04,7.16),(.78,7.11,7.18),(.84,6.45,6.5)],'Walnut')
    axis=(0,1,0) if neutral else (0,0,1)
    tube('Forearm',elbow,wrist,[(-.28,3.28,3.1),(-.16,5.24,5.49),(.04,6.12,6.08),(.39,6.2,6.21),(.79,5.41,5.31),(1.15,4.39,4.4)],'Dune',axis)
    for j in range(3):
        mid=.24+j*.215; w=6.47-.22*j
        tube('Linen winding',elbow,wrist,[(mid-.14,w-.49,w-.46),(mid-.1,w,w),(mid+.09,w+.02,w),(mid+.14,w-.31,w-.31)],['Dune','Flax','Dune'][j],axis)
    part('Glove'+side,label+'手套',wrist)
    tube('Glove cuff',elbow,wrist,[(.79,5.58,5.58),(.83,6.17,6.18),(1.04,5.91,5.92),(1.12,5.21,5.16)],'Palm',axis)
    if neutral:
        def finger(name,rows,c):return sweep(name,[(s*x,y,z,w,d) for x,y,z,w,d in rows],c,(0,1,0),12,2.34)
        finger('Palm',[(27.73,-3.6,28.74,4.41,4.46),(28.96,-4.22,26.3,5.37,4.26),(30.03,-4.86,23.47,5.87,4.11),(30.32,-5,21.53,5.61,3.42),(30.4,-5,20.92,4.92,2.83)],'Glove')
        for j in range(4):
            x=30.83-.32*(j-1.5)**2;y=-8.94+2.61*j;z=21.84+(.34,0,.21,.99)[j]
            finger('Finger',[(x-.39,y,z+1.34,1.42,2.06),(x+.1,y,z-.67,1.46,1.94),(x-.18,y,z-2.59,1.4,1.72),(x-1.12,y,z-4.22,1.18,1.32),(x-2.04,y,z-4.7,.74,.71),(x-2.38,y,z-4.79,.28,.28)],'Glove')
        finger('Thumb',[(28.65,-7.76,26.72,2.51,2.29),(27.58,-9.76,24.79,2.14,2.02),(26.13,-10.62,22.69,1.89,1.77),(25.49,-10.44,21.37,1.32,1.24),(25.23,-10.26,21.12,.71,.71)],'Glove')
    else:
        cx,cy,cz=(-6.68,-28.71,36.5) if s<0 else (10.88,-22.14,36.96)
        def knuckle(name,rows,c):return sweep(name,[(cx+s*x,cy+y,cz+z,w,d) for x,y,z,w,d in rows],c,(0,0,1),12,2.42)
        knuckle('Back of hand',[(2.64,5.14,0,4.59,4.49),(2.04,2.7,0,5.31,4.71),(.9,-.16,0,5.7,4.04),(.1,-2.36,0,5.44,3.21),(-.76,-3.86,0,4.8,2.35)],'Glove')
        for i in range(4):
            z=(1.5-i)*2.54;dy=(i-1.41)**2*.49
            knuckle('Curled finger',[(.89,-1.3+dy,z,1.48,2.08),(-.17,-3.38+dy,z,1.48,2.13),(-1.68,-4.2+dy,z,1.43,1.86),(-3.73,-4.29+dy,z,1.34,1.64),(-5.09,-3.13+dy,z,1.3,1.53),(-5.22,-1.39+dy,z,1.18,1.34),(-5.04,-.47+dy,z,.61,.92)],'Glove')
        knuckle('Thumb',[(.79,1.71,3.25,2.28,2.5),(-.93,.73,4.61,2.15,2.38),(-3.57,-.57,4.97,1.97,2.17),(-4.47,-2.34,4.34,1.73,1.93),(-4.29,-3.15,4.05,.95,1.04)],'Glove')

if not neutral:
    part('Cup','旧铁杯',(-5.13,-33.2,36.5))
    x,y=-22.69,-34.64
    sections=[(25.68,7.81),(25.94,8.93),(26.75,9.52),(41.79,9.77),(42.23,9.94),(42.64,9.94),(42.84,9.61),(42.82,9.19),(42.5,8.95),(41.52,9.02),(28.26,8.74),(27.4,8.28),(27.14,7.61)]
    cup=lathe('Spun tin',[(z+2,r,r,x,y) for z,r in sections],'Tin',24,2.12)
    cup.data.materials.append(M['Rim']);cup.data.materials.append(M['Tarnish'])
    for f in cup.data.polygons:
        if 3<=f.index//24<8:f.material_index=1
        elif f.index//24>=9:f.material_index=2
    wire('Handle',[(x+9.27,y,42.28),(x+13.26,y+.62,42.28),(x+16.39,y+1.45,41.21),(x+17.21,y+1.45,39.91),(x+17.21,y+1.45,32.9),(x+15.43,y+.72,31.12),(x+9.17,y,31.12)],1.03,'Nickel',(0,1,0),10)
