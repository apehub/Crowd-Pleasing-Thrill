# Cutaway ivory field coat over a darker uniform, back pleat and folded collar.
part('Coat','白外套与翻领',(0,0,32))
lathe('Uniform',[(24,14.7,11.6),(28,14.2,11.24),(34,13.55,10.6),(41,15.06,11.62),(46,15,10.8),(49.4,10.2,8.4),(51,7.8,7.55)],'Dress',26,2.7)
lathe('Neckband',[(45.8,9,8.5),(47.14,11.9,10.13),(48.73,11.95,10.6),(50.8,10.72,9.6),(52,8.9,8.32)],'Deep',26,2.5)
# Open mesh with edge returns. Front borders taper toward waist, hem longer at back.
def fabric(name,rows,shade,hem):
    n=40;vs=[];fs=[];k=len(rows)
    for inner in (False,True):
        for j,(z,w,d,gap) in enumerate(rows):
            for i in range(n+1):
                t=gap+(2*pi-2*gap)*i/n; sx=sin(t);sy=-cos(t);scale=(abs(sx)**2.57+abs(sy)**2.57)**(-1/2.57)
                f=.58*exp(-j*.38)*sin(t*7+.25*j)-.84*inner
                level=z+(1.64*cos(t)+.52*sin(t*4+.6))*exp(-j*.53)
                vs.append(V(((w+f)*sx*scale,(d+f)*sy*scale,level)))
    m=(n+1)*k
    for j in range(k-1):
        for i in range(n):
            q=j*(n+1)+i;fs.append((q,q+1,q+n+2,q+n+1))
    fs.extend([tuple(a+m for a in face[::-1]) for face in list(fs)])
    edge=[*range(n),*range(n,m-n-1,n+1),*range(m-1,m-n-1,-1),*range(m-n-1,0,-n-1)]
    for a,b in zip(edge,edge[1:]+edge[:1]):fs.append((a,b,b+m,a+m))
    o=mesh(name,vs,fs,shade);o.data.materials.append(M[hem]);o.data.materials.append(M['Shadow'])
    for p in o.data.polygons:
        if p.index<n or p.index>=2*n*(k-1):p.material_index=1
        elif p.index>=n*(k-1):p.material_index=2
fabric('Coattails',[(14.84,21.6,15.61,.59),(15.75,21.58,15.61,.57),(18.21,20.7,15.06,.54),(22,19.52,14.39,.49),(26,18.3,13.48,.4),(30,16.59,12.44,.28),(33.5,15.95,11.96,.19),(37.5,16.6,12.68,.29),(43.42,17.62,12.49,.49),(46.42,16.1,11.92,.54),(48.31,11.62,10.9,.74)],'Cream','Hem')
for s in [-1,1]:
    sweep('Turnback',[(s*9.34,-6.9,48.25,2.57,1.46),(s*8.43,-10.63,45.12,3.12,1.12),(s*6.54,-12.05,42.4,2.54,1.02),(s*4.29,-12.53,38.54,1.97,.82),(s*2.7,-12.34,35.72,.44,.48)],'Collar',n=10,power=3.75)
    box('Coat pocket',(s*15,-10,24.87),(7.58,1.49,6.61),'Cream',.64,38*s)
    box('Pocket top',(s*15.46,-10.44,27.41),(7.96,1.16,1.71),'Hem',.39,38*s)
    box('Pocket stud',(s*15.81,-10.95,27.37),(.96,.52,.91),'Brass',.18,38*s)
for z,y in [(37.89,-11.27),(41.46,-11.66),(45.03,-11.16)]:oval('Brass fastener',(0,y,z),(.68,.56,.68),'Brass',10)
part('Straps','背包肩带',(0,0,46))
for s in (-1,1):
    sweep('Strap',[(s*8.57,-10.71,31.9,1.94,.72),(s*10.3,-11.07,38.53,2.01,.75),(s*11.54,-9.68,44.82,2.14,.88),(s*12.38,-5.39,47.46,2.24,.86),(s*12.4,1.82,48.32,2.15,.88),(s*12.06,9.4,47.46,2.23,.81),(s*11.76,14.58,43.4,2.23,.94)],'Strap',n=10,power=4)
    box('Adjuster',(s*10.72,-11.56,40.85),(4.61,1.52,3.06),'Brass',.39,18*s)
    box('Threaded strap',(s*10.86,-12.11,40.85),(3.45,1.19,1.64),'Belt',.28,18*s)
part('Pack','皮革急救背包',(0,11.8,39))
box('Satchel',(0,18.81,34.66),(40.18,16.33,27.31),'Bark',2.17)
box('Gusset',(0,25.95,34.6),(36.45,4.11,23.98),'Strap',1.49)
box('Back pouch',(0,28.27,30.37),(30.98,5.75,13.79),'Russet',1.46)
box('Lid',(0,20.02,43.66),(40.87,17.76,10.87),'Russet',2.17)
box('Lid welt',(0,28.55,39.88),(37.31,1.36,1.64),'Tan',.44)
for s in (-1,1):
    box('Side pocket',(s*23.95,22.2,32.52),(10.83,15.46,24.18),'Bark',1.69)
    box('Side flap',(s*24.53,22.2,41.57),(10.94,15.72,6.72),'Russet',1.31)
    box('Side latch',(s*29.91,22.2,37.45),(1.12,3.17,9.76),'Belt',.38)
    box('Catch',(s*30.51,22.2,37.45),(.56,2.47,1.47),'Brass',.18)
    box('Buckle strap',(s*10.07,30.69,36.12),(3.68,1.35,16.4),'Strap',.51)
    box('Upper catch',(s*10.07,29.11,41.6),(3.7,3.99,5.52),'Strap',.54)
    box('Buckle',(s*10.07,31.51,36.72),(4.39,.93,4.22),'Brass',.32)
    box('Buckle inset',(s*10.07,32.03,36.72),(2.89,.44,2.95),'Belt',.18)
    box('Tongue',(s*10.07,32.31,36.05),(.69,.36,2.21),'Brass',.13)
# Top roll and a pair of broad retaining loops.
def roll(name,profile,c):
    return lathe(name,[(x,r,r) for x,r in profile],c,24,2.22,lambda v,t,j:V((v.z,v.x+33.27,v.y+52.65)))
roll('Rolled blanket',[(-22.87,5.53),(-22.38,7.22),(-20.57,8.09),(-16.47,8.35),(-13.56,7.71),(-10.49,8.16),(0,8.45),(10.5,8.11),(13.7,7.73),(17.04,8.38),(21.21,8.28),(22.61,7.56),(22.95,5.91)],'Bark')
for s in (-1,1):
    roll('Roll strap',[(s*x,r) for x,r in [(11.81,8.16),(12.07,8.53),(15.2,8.64),(15.52,8.18)]],'Belt')
    ps=[]
    for j in range(50):
        t=j*.26;r=.87+.367*t;ps.append((22.93*s,33.27+cos(t)*r,52.65+sin(t)*r))
    wire('Rolled edge',ps,.24,'Wrap',(1,0,0),6)
part('Belt','腰带与搭扣',(0,0,32))
lathe('Waist belt',[(29.14,16.62,12.84),(29.52,17.48,13.21),(33.55,16.88,12.98),(34.18,16.33,12.65)],'Belt',32,2.75)
box('Clasp',(0,-13.26,31.72),(7.09,1.82,4.65),'Brass',.44)
box('Inset',(0,-14.19,31.72),(5.05,.45,2.84),'Deep',.18)
box('Pin',(1.36,-14.45,31.72),(3.04,.47,.61),'Brass',.21)
for s in (-1,1):box('Keeper',(6.33*s,-12.57,31.72),(1.72,1.65,5.41),'Russet',.39,11*s)
