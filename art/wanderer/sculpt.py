"""Wanderer — wardrobe in centimetres, front -Y, level soles at Z=0."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec(compile((src/'forms.py').read_text('utf8'),'forms.py','exec'))
neutral='neutral' in args
stem='Wanderer_A' if neutral else 'Wanderer'
suffix='A_' if neutral else ''
mat('Stamp','ad7136',.94,0,'Mark.png');mat('Board','ac743a',.93,0,'Kraft.png')
mat('Madder','b75328',.93,0,'Sienna.png')
for k,c in {'Inside':'17110b','Flute':'754624','Fold':'c88d4d','Tape':'c59155','Dusk':'301f17','Soot':'39291d','Walnut':'583823','Saddle':'855329','Amber':'a76e35','Ochre':'c48542','Wrap':'704a29','Dune':'bc925d','Flax':'dcbd89','Boot':'714627','Heel':'4a3122','Cap':'796352','Rubber':'362b24','Glove':'837b6d','Palm':'5d5347','Seam':'a29077','Lining':'68301b','Garnet':'903818','Piping':'ca6a32'}.items():mat(k,c,.88)
mat('Brass','bc9556',.59,.51);mat('Nickel','a49b8d',.5,.46);mat('Tin','99978c',.51,.48);mat('Rim','c6c3b9',.33,.59);mat('Tarnish','635e52',.62,.36)

def wire(name,points,r,c,axis=(0,0,1),n=8):
    return sweep(name,[(*p,r,r) for p in points],c,axis,n)

def apply(o):
    bpy.context.view_layer.objects.active=o
    for mod in list(o.modifiers):bpy.ops.object.modifier_apply(modifier=mod.name)

def cut(o,tool):
    apply(tool);bpy.context.view_layer.update()
    m=o.modifiers.new('Cutout','BOOLEAN');m.operation='DIFFERENCE';m.solver='EXACT';m.object=tool
    apply(o);objects.remove(tool);bpy.data.objects.remove(tool,do_unlink=True)

def paper(o,axis=0):
    layer=o.data.uv_layers.new(name='Paper')
    for i,loop in enumerate(o.data.loops):
        x,y,z=(o.data.vertices[loop.vertex_index].co+owner.location)*100
        layer.data[i].uv=[(x/46+.5,(z-54)/46),(y/43+.5,(z-54)/46),(x/46+.5,y/43+.5)][axis]

part('Hood','纸箱 · 交叉骨印花',(0,0,55))
# A hollow folded carton. The viewing slots and side vents go through the board.
front=box('Printed panel',(0,-21,76.87),(46,1,45.74),'Stamp',.01)
front.modifiers.clear()
for s in [-1,1]:cut(front,box('Window cutter',(s*10.82,-21,62.29),(9.62,4,5.18),'Inside',.36))
paper(front);bevel(front,.145)
for s in [-1,1]:
    side=box('Side flap',(22.49*s,0,76.86),(1.02,41.16,45.72),'Board',.01);side.modifiers.clear()
    cutter=lathe('Vent cutter',[(-1.8,3.68,3.68),(1.8,3.68,3.68)],'Inside',24,2,lambda v,t,j:V((s*22.5+v.z,v.x-1.65,v.y+62.73)))
    cut(side,cutter);paper(side,1);bevel(side,.14)
    lid=box('Top flap',(11.55*s,0,99.68),(22.9,42.86,.64),'Board',.135);paper(lid,2)
    box('Crimp',(s*22.81,0,54.22),(.38,40.87,.44),'Flute',.09)
    box('Fold return',(s*22.98,18.2,77.27),(.12,3.47,44.15),'Flute',.05)
    box('Fold lip',(s*23.03,18.4,77.27),(.11,3.16,44.04),'Board',.04);paper(objects[-1],1)
    for h in (59,95): box('Staple',(s*23.11,18.2,h),(.15,1.36,.29),'Tarnish',.06)
rear=box('Back flap',(0,21,76.87),(46,1,45.74),'Board',.135);paper(rear)
box('Packing tape',(0,0,100),(4.53,43.02,.12),'Tape',.045)
box('Tape end',(0,21.51,96.8),(4.53,.14,6.46),'Tape',.04)
box('Top seam',(0,0,100.065),(.19,42.53,.035),'Amber',.012)
box('Short tab',(0,-21.53,98.68),(4.53,.15,2.54),'Tape',.05)
part('Shade','头罩内衬',(0,0,54))
box('Light trap',(0,0,72.4),(41.6,38.62,36.85),'Inside',2.02)
lathe('Balaclava',[(47.2,10.3,10),(52,15.51,15.78),(56,17.5,17.2),(60,17,16.85)],'Inside',20,2.76)
# Spacers sit behind the unprinted panel, outside the sight lines.
for s in (-1,1):box('Liner pad',(s*15.7,19.94,76),(5.1,2.58,27.24),'Inside',.48)

part('Cape','赭红披风',(0,4,49))
# Fan a continuous, lined textile surface around the shoulders, then drift outboard.
# The short edge rounds onto the arm; the opposite corner lifts behind the feet.
U=64;N=26
def cloth(u,t):
    w=t**.8;long=0 if neutral else 1
    a=(2*u-1)*(1.5+long*(.92*u**3)*abs(2*u-1)**1.4)
    phase=5.25*pi*(2*u-1)+.77*sin(t*4+u*6)+.64*t
    fold=(.53+1.32*t)*sin(phase)+.31*sin(phase*2+.74)
    rx=16.4+8.2*(1-exp(-t*7))+8.1*t+fold+long*7.2*(1-u)**3
    x=sin(a)*rx+long*(15.2*t**1.53-5.2*t*u**16+u**6*12.6*exp(-((t-.32)/.26)**2))
    y=cos(a)*(13.2+8*w+fold)+2.5+t*(9+3*long)+long*(3*t*t*(.3+u)-2.6*u**6+7*(1-u)**3*t)
    hem=4.3+.94*sin(u*17+1.2)+.66*sin(u*39+.8)+2*(1-u)**5+long*(9.6*exp(-((u-.8)/.14)**2)-2.4*u**10+1.4*sin(u*9))
    z=51.9+(hem-51.9)*t-2.8*sin(pi*t)*abs(2*u-1)**4+.42*sin(14*u)*sin(t*pi)
    return V((x,y,z))
vs=[];fs=[];uv=[]
for j in range(N+1):
    for i in range(U+1):vs.append(cloth(i/U,j/N))
for j in range(N):
    for i in range(U):
        a=j*(U+1)+i;fs.append((a,a+1,a+2+U,a+1+U));uv.append([(i/U,1-j/N),((i+1)/U,1-j/N),((i+1)/U,1-(j+1)/N),(i/U,1-(j+1)/N)])
# Generate the lining with identical topology; no open edges in the exported cape.
L=len(vs)
for j in range(N+1):
    for i in range(U+1):
        k=j*(U+1)+i
        du=vs[k+(i<U)]-vs[k-(i>0)];dt=vs[k+(U+1)*(j<N)]-vs[k-(U+1)*(j>0)]
        vs.append(vs[k]-du.cross(dt).normalized()*.39)
fs.extend([tuple(k+L for k in reversed(f)) for f in list(fs)])
loop=[*range(U),*range(U,L-U-1,U+1),*range(L-1,L-1-U,-1),*range(L-U-1,0,-U-1)]
for a,b in zip(loop,loop[1:]+loop[:1]):fs.append((a,b,b+L,a+L))
cape=mesh('Windblown mantle',vs,fs,'Madder',True,uv);cape.data.materials.append(M['Lining']);cape.data.materials.append(M['Piping'])
for f in cape.data.polygons:
    if f.index>=U*N:f.material_index=1 if f.index<2*U*N else 2

part('Scarf','堆叠领巾',(0,0,48))
for i,(z,rx,ry) in enumerate([(44.8,16.9,14.2),(48.4,18.77,15.3),(51.82,18.53,16.28)]):
    def drape(v,t,j):
        v.z+=(-2.82+i*.6)*cos(t)+sin(t+.45)*[1.92,-2.1,.71][i]+.36*sin(4*t+.8*i)
        return v
    lathe('Bias fold',[(z-2.69,rx-3,ry-3),(z-2.12,rx-.76,ry-1),(z-.66,rx,ry),(z+.96,rx+.24,ry+.15),(z+2.39,rx-1,ry-.82),(z+3.08,rx-3,ry-2.62)],['Soot','Walnut','Soot'][i],36,2.25,drape)
sweep('Tucked end',[(-9,-10,48,3.4,1.5),(-8.4,-13.1,43,3.25,1.25),(-7.86,-13.43,38.58,3.22,.95),(-8.56,-12.64,35.84,2.56,.68),(-10,-12.24,34.21,.25,.2)],'Walnut',n=10,power=3.5)
part('Tunic','旅衣',(0,0,30))
lathe('Dust coat',[(24,17.72,12.21),(25.71,17.41,12),(29.3,15.86,11),(34,14,10.52),(39,15.65,11.78),(43.1,16.21,11.57),(47.8,14.44,10.97),(51,11,9)],'Wrap',28,2.6,lambda v,t,j:v+V((0,0,.84*sin(4*t+.31*j))))
box('Facing',(0,-11.69,39),(2.43,1.58,13.4),'Walnut',.39)
for h in (36.8,40):box('Toggle',(0,-12.67,h),(3.42,.88,.82),'Brass',.32,9,'Y')
for s in [-1,1]:
    sweep('Shoulder binding',[(s*8.2,-9.92,33,1.76,.7),(s*9.33,-10.06,40,1.96,.89),(s*10.04,-8,45,2,.8),(s*10,0,47.4,2,.8),(s*9.28,9,43,2,.8),(s*8.2,9.92,33,1.76,.7)],'Saddle',n=10,power=3.5)
    box('Loop',(s*9.22,-10.69,38.89),(4.38,1.55,2.85),'Brass',.33,17*s)
    box('Strap',(s*9.22,-11.23,38.89),(3.19,1.24,1.59),'Walnut',.21,17*s)
part('Belt','皮带与行囊',(0,0,32))
lathe('Waistband',[(29,15.7,11.21),(29.53,16.68,11.93),(33.6,16.02,11.69),(34,15.27,10.85)],'Heel',28,2.7)
box('Brass frame',(0,-12.27,31.58),(7.34,1.33,4.91),'Brass',.52)
box('Belt inset',(0,-13,31.58),(5.24,.48,3.02),'Soot',.16)
box('Belt pin',(1.2,-13.29,31.58),(3.41,.47,.68),'Brass',.2)
for s in (-1,1):
    box('Keeper',(s*6.23,-11.63,31.52),(1.68,1.85,5.8),'Saddle',.35,12*s)
    box('Pouch',(s*14.6,-6.54,30.13),(8.66,6.53,8.9),'Saddle',1.07,41*s)
    box('Flap',(s*15.31,-7.33,31.78),(8.97,6.36,4.21),'Amber',.68,41*s)
    box('Stud',(s*17.4,-9.76,31.25),(1.21,.69,1.15),'Brass',.3,41*s)
part('Hips','裤腰',(0,0,27))
lathe('Seat',[(21,12.3,7.1),(22.7,16.9,10.3),(27.41,17.34,10.64),(30.33,14.9,9.86)],'Soot',20,2.8)
exec(compile((src/'limbs.py').read_text('utf8'),'limbs.py','exec'))
