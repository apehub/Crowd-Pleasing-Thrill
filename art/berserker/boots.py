for s,side,label in [(1,'.L','左'),(-1,'.R','右')]:
    part('Leg'+side,label+'裤腿',(s*10,0,26))
    ankle=s*12.2 if neutral else (-16.46 if s<0 else 14.11)
    toe=radians(0 if neutral else (-9 if s<0 else -27))
    def bootpos(x,y,z):
        return V((ankle+x*cos(toe)-y*sin(toe),x*sin(toe)+y*cos(toe),z))
    def shoe(name,rows,c,p=2.9,n=20):
        return lathe(name,rows,c,n,p,lambda v,t,i:bootpos(*v))
    def detail(name,xyz,size,c,rad=.2):
        return box(name,bootpos(*xyz),size,c,rad,toe*180/pi)
    lathe('Breeches',[(12,7.62,7.44,ankle,0),(16,8.53,8.91,ankle,-.31),(18.92,9.49,9.73,ankle*.91,-.4),(20.5,9.24,9.67,ankle*.89,-.82),(22.76,9.87,10.45,ankle*.77,-.24),(26.8,8.85,9.51,s*9.37,0),(29.43,7.27,7.2,s*8.8,0)],'Hide',20,2.4,lambda v,t,i:v+V((0,0,.71*sin(t*2+i*1.72))))
    for j in range(2):
        z=16.27+j*2.53
        shoe('Puttee',[(z-1,8.38,8.85),(z-.72,9.28,9.51),(z+.8,9.57,9.85),(z+1.3,8.45,8.91)],'Saddle' if j else 'Boot',2.47,18)
    part('Boot'+side,label+'厚底靴',bootpos(0,0,12))
    shoe('Outsole',[(0,9.1,13.74,0,-3.7),(.6,10.16,14.44,0,-3.7),(2.74,10.33,14.61,0,-3.7),(3.48,10.06,14.45,0,-3.7)],'Rubber',3.16)
    shoe('Stacked leather',[(2.78,10.23,14.45,0,-3.7),(3.11,10.54,14.72,0,-3.7),(4.14,10.44,14.6,0,-3.7),(4.6,9.93,14.23,0,-3.7)],'Heel',3.2)
    shoe('Oiled hide',[(4,10.1,14.45,0,-3.68),(5.98,10.08,14.43,0,-3.64),(8.12,9.81,13.82,0,-3.21),(9.42,9.39,13.08,0,-2.77),(10.11,8.93,11.6,0,-1.65),(11.32,8.68,9.81,0,-.65),(13.82,8.85,9.06),(16.28,8.28,8.52)],'Boot',2.96)
    # Curved toe reinforcement fades under the vamp towards the ankle.
    shoe('Waxed toe',[(3.97,9.48,6.04,0,-12.03),(4.6,9.78,6.54,0,-11.77),(6.69,9.76,6.16,0,-11.82),(8.17,9.36,5.91,0,-11.41),(9.36,8.91,5.54,0,-10.91),(10.01,7.7,4.32,0,-10.08),(10.23,5.41,3.91,0,-9.25)],'Gunmetal',2.85)
    shoe('Gaiter',[(12.62,8.5,9.01),(13.3,9.51,9.73),(15.74,9.73,9.95),(16.3,9.15,9.68),(16.49,8.6,8.72)],'Heel',2.76)
    detail('Tongue',(0,-9.02,12.63),(10.8,3.35,6.69),'Saddle',1.06)
    for z,dy in [(10.86,-11.04),(13.27,-10.62)]:
        wire('Tie',[bootpos(x,dy+.066*x*x,z+.31*cos(x*.64)) for x in (-6,-4,0,4,6)],.52,'Wrap')
    detail('Clasp',(s*9.45,-1.52,14.42),(1.28,5.6,3.32),'Brass',.35)
    detail('Buckle insert',(s*10.09,-1.52,14.42),(.4,3.45,1.81),'Walnut',.14)
    detail('Heel tab',(0,9.91,10.16),(4.81,1.73,10.93),'Heel',.58)
    for j in [-1,0,1]:detail('Tread',(4.22*j,-18.07+.31*j*j,1.4),(2.6,.71,1.96),'Soot',.26)

