# Stylised, oversized cartoon relic. Silhouette and bands follow the reference diagonal.
part('Relic','战姿道具 · 棘纹战棍',(4,-28,25))
origin=V((6.32,-28.5,23.63)); along=V((-.725,-.17,.631)).normalized();across=V((along.z,0,-along.x)).normalized();front=across.cross(along).normalized()
def frame(p,t,j):return origin+along*p.z+across*p.x+front*p.y
def section(name,profile,c,n=12,roundness=2.2,soft=False):
    return lathe(name,[(z,r,r) for z,r in profile],c,n,roundness,frame,smooth=soft)
section('Burnished pommel',[(-10.16,1.87),(-9.54,3.36),(-7.05,3.42),(-6.61,2.22)],'Steel',12,2.32)
section('Dark binding',[(-7.1,2.49),(-6.36,2.76),(9.32,2.72),(9.8,3.21)],'Wrap',12,2.3,True)
for z in (-6.43,-4.84,4.51,6.04,7.56):section('Grip wrap',[(z-.66,2.66),(z-.5,2.87),(z+.45,2.89),(z+.62,2.68)],'Walnut',12,2.33,True)
section('Faceted club',[(7.2,2.74),(10,3.75),(13,4.11),(29,6.28),(39,7.24),(43.22,7.23),(44.44,6.44)],'Wood',12,2.16)
for z,r in [(9.88,4.07),(29.6,6.7),(41,7.71)]:
    section('Clamp',[(z-1.45,r-.55),(z-1.22,r+.08),(z+.93,r+.27),(z+1.26,r-.39)],'Gunmetal')
    section('Rim',[(z+.3,r+.17),(z+.44,r+.43),(z+.84,r+.43),(z+1.01,r+.21)],'Steel')
section('End cap',[(43.17,7.11),(43.7,7.3),(44.97,6.54),(45.33,5.04)],'Iron')
section('End stud',[(44.9,3.2),(45.29,3.48),(46.4,2.29)],'Brass')
for j,(z,r) in enumerate([(28.9,6.57),(35.46,6.96),(41.05,7.47)]):
    for i in range(6):
        theta=2*pi*(i+.43*(j%2))/6
        n=across*cos(theta)+front*sin(theta)
        p=origin+along*z+n*r
        sweep('Low-poly thorn',[(*(p+n*h),w,w) for h,w in [(-.93,1.58),(.18,1.84),(1,1.37),(3.27,.21)]],'Steel' if i%2==0 else 'Gunmetal',along,6,2,False)
