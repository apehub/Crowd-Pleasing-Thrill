# The pose changes the two sleeve sections, not the scale of the hands or torso.
for s,side,label in [(1,'.L','左'),(-1,'.R','右')]:
    part('Arm'+side,label+'袖与臂章',(15*s,0,43))
    if neutral:
        shoulder=V((s*14.51,0,44.45));elbow=V((s*22.7,-.64,35.2));wrist=V((s*28.12,-3.74,27.9))
    elif s<0:
        shoulder=V((-14.72,.05,44.36));elbow=V((-19.84,-9.53,39.52));wrist=V((-17.24,-20.25,42.85))
    else:
        shoulder=V((15.22,-.7,44.7));elbow=V((21.02,-9.54,36.39));wrist=V((14.39,-18.38,35.77))
    def tube(name,a,b,rows,material,axis=(0,1,0)):
        return sweep(name,[(*a.lerp(b,h),w,d) for h,w,d in rows],material,axis,16,2.22)
    d=(elbow-shoulder).normalized();sidevec=V((s,0,0))
    outwards=(sidevec-d*sidevec.dot(d)).normalized();along=d.cross(outwards)
    tube('Sleeve',shoulder,elbow,[(-.25,4.08,4.51),(-.08,6.4,6.02),(.11,7.04,6.98),(.34,7.36,7.27),(.64,6.85,6.83),(.82,6.79,6.83),(.97,6.31,6.27),(1.16,5.82,5.52),(1.28,3.26,3.02)],'Cream',outwards)
    tube('Sleeve turn',shoulder,elbow,[(.59,6.68,6.7),(.63,7.1,7.1),(.89,6.99,6.99),(.94,6.49,6.47)],'Hem',outwards)
    tube('Cuff edge',shoulder,elbow,[(.68,7.1,7.1),(.71,7.25,7.25),(.87,7.14,7.1),(.89,6.91,6.91)],'Collar',outwards)
    # Curved insignia sits directly on the sleeve.
    def patch(v,t,j):
        q=(v.x/7.2)+s*(.77 if neutral else 1.37);return shoulder.lerp(elbow,.37)+d*v.y+(cos(q)*outwards+sin(q)*along)*(7.53+v.z)
    for w,h in [(2.91,1.03),(1.04,2.93)]:
        off=.05 if h>w else 0
        lathe('Medical patch',[(-.44,w,h),(.18+off,w,h)],'Red',20,8,patch,False)
    axis=(0,1,0) if neutral else (0,0,1)
    tube('Forearm',elbow,wrist,[(-.33,3.49,3.12),(-.15,5.41,5.47),(.07,5.88,5.75),(.46,5.69,5.65),(.89,4.79,4.71),(1.1,4.31,4.26)],'Skin',axis)
    part('Glove'+side,label+'手套',wrist)
    tube('Gauntlet',elbow,wrist,[(.3,5.84,5.76),(.38,6.3,6.32),(.51,6.39,6.43),(.87,5.59,5.63),(1.11,5.17,5.07),(1.26,4.7,4.68)],'Glove',axis)
    tube('Piping',elbow,wrist,[(.33,6.11,6.17),(.357,6.48,6.51),(.414,6.55,6.55),(.46,6.29,6.29)],'Piping',axis)
    tube('Wristband',elbow,wrist,[(.83,5.47,5.49),(.87,5.95,5.89),(1.01,5.71,5.69),(1.04,5.19,5.21)],'Palm',axis)
    exec(compile((src/'hands.py').read_text('utf8'),'hands.py','exec'))
    if not neutral and s<0:
        # A horizontal grip; the fingers curl down and under the handle.
        held_start=len(objects)
        oval('Grip palm',(-17.09,-24.38,39.38),(6.47,4.54,4.34),'Glove')
        for j in range(4):
            x=-21.13+2.67*j;z=39.4-.24*(j-1.49)**2
            sweep('Fingers',[(x,-25.09,z+1.56,1.51,1.91),(x,-27.02,z+1.1,1.55,1.76),(x,-28.26,z-.63,1.51,1.64),(x,-28.44,z-2.54,1.41,1.49),(x,-27.34,z-3.92,1.36,1.27),(x,-25.86,z-4.19,1.21,1.18),(x,-25.29,z-4.01,.62,.71)],'Glove',n=10,power=2.35)
        sweep('Thumb',[(-13.34,-22.39,40.2,2.33,2.43),(-11.21,-24.06,38.91,2.32,2.04),(-10.88,-25.65,37.7,2.03,1.79),(-11.78,-27.1,37.59,1.61,1.44),(-12.85,-27.69,37.73,.87,.81)],'Palm',(0,0,1),10)

if not neutral:
    for piece in objects[held_start:]:piece.location.z+=.0342
    part('Kit','急救箱',(-17,-25.9,37))
    grip_origin=owner.location+V((0,0,.0342))
    centre=V((-17,-25.9,23.83))
    def item(name,x,y,z,size,c,w=.25):return box(name,centre+V((x,y,z)),size,c,w)
    item('Kit body',0,0,0,(22.74,12.8,17.73),'Bag',1.46)
    item('Lip',0,0,6.04,(22.99,13.1,.73),'BagEnd',.27)
    item('Cap',0,0,7.37,(23.13,13.14,2.52),'Cloth',.81)
    for i in [-1,1]:
        item('Guard',i*10.67,0,-7.51,(1.52,12.72,2.26),'BagEnd',.5)
        item('Handle foot',i*7.52,0,8.88,(3.38,3.2,1.16),'Belt',.38)
        item('Fastener',i*8.38,-6.57,5.99,(2.19,.74,3.14),'Steel',.27)
        item('Fastener inset',i*8.38,-7,5.51,(1.19,.29,1.01),'Belt',.12)
        item('Hinge',i*7.22,6.45,6.18,(4.15,.67,1.68),'Brass',.26)
    for j,(w,h) in enumerate([(9.44,3.12),(3.1,9.49)]):item('Red cross',0,-6.44-.035*j,-.49,(w,.26,h),'Red',.115)
    wire('Case handle',[(-24.51,-25.9,32.53),(-24.51,-25.9,35.56),(-23.98,-25.9,36.51),(-22.82,-25.9,37.07),(-11.17,-25.9,37.07),(-10.02,-25.9,36.51),(-9.49,-25.9,35.56),(-9.49,-25.9,32.53)],1.02,'Belt',(0,1,0),10)
    owner.location=grip_origin
