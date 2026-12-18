# The right grip wraps the shaft in front of the torso. Positive X is the character's left.
for s,side,cn in [(-1,'.R','右'),(1,'.L','左')]:
    a=V((s*17.35,-1.81,40.89));part('Arm'+side,cn+'侧裸臂',a)
    if neutral:b=V((s*24.6,-.85,32.31));d=V((s*30.71,-3.16,23.24))
    elif s<0:b=V((-21.14,-9.74,32.81));d=V((-20.53,-16.93,32.24))
    else:b=V((21.85,-8.65,33.26));d=V((17.92,-16.68,28.46))
    axis=(0,1,0) if neutral else (1,0,0)
    seg('Shoulder',a,b,[(-.38,2.93,2.88),(-.26,5.53,5.48),(.02,6.51,6.49),(.38,6.91,6.83),(.8,6.57,6.64),(1.09,5.97,6.09),(1.24,4.22,4.24)],'Sun',axis,22,2.14)
    if neutral:
        # Continue the upper arm directly under the wrist wrap without a skin-on-skin ridge.
        seg('Forearm',b,d,[(-.22,4.1,4.11),(.09,5.35,5.36),(.33,5.68,5.7),(.78,5.52,5.46),(1.06,4.99,5.21)],'Sun',axis,18)
    else:
        seg('Forearm',b,d,[(-.31,5.04,5.07),(-.08,6.37,6.29),(.18,6.42,6.24),(.78,5.72,5.59),(1.06,4.99,5.21)],'Sun',axis,18)
        oval('Elbow',b,(6.42,6.26,6.25),'Sun',18)
    part('Glove'+side,cn+('侧握杖手与护腕' if s<0 and not neutral else '手与护腕'),d)
    seg('Hide vambrace',b,d,[(.1,5.81,5.7),(.18,6.65,6.67),(.45,7.06,7.12),(.86,6.31,6.31),(1.11,5.9,5.73)],'Cuff',axis,20)
    seg('Welt',b,d,[(.16,6.4,6.35),(.2,6.9,6.96),(.27,7.09,7.11),(.31,6.7,6.71)],'Wrap',axis,20)
    seg('Undercuff',b,d,[(.83,6.31,6.29),(.88,6.74,6.56),(1.13,6.35,6.27),(1.19,5.26,5.71)],'Grip',axis,18)
    if neutral:
        seg('Palm',d,(s*34.64,-4.42,16.44),[(-.26,4.54,4.51),(.16,5.81,4.63),(.5,6.09,4.18),(.92,5.46,3.58),(1.1,5,2.66)],'Grip')
        for j in range(4):
            y=-8.23+j*2.73;z=16.74+.36*(j-1.33)**2
            sweep('Finger',[(s*33.84,y,z+2.07,1.44,2.01),(s*34.76,y,z,1.44,2.09),(s*34.91,y,z-1.67,1.42,1.61),(s*34.38,y,z-3.33,1.39,1.54),(s*33.67,y,z-4.43,1.16,1.17),(s*33.26,y,z-4.86,.49,.54)],'Sun',(0,1,0),12,2.22)
        oval('Thumb',(s*29.52,-8.21,19.84),(2.33,2.44,4.18),'Sun',16,2.21,-s*24)
    elif s<0:
        oval('Palm',(-24.44,-19.32,33.47),(6.72,4.61,6.53),'Grip',22,2.61)
        for j in range(4):
            z=37.09-j*2.58;xx=-25.74+.43*j
            sweep('Curled finger',[(xx-3.15,-20.14,z,1.53,2.07),(xx-3.34,-22.31,z,1.53,1.85),(xx-2.64,-24.33,z,1.44,1.83),(xx-.5,-25.13,z,1.41,1.67),(xx+1.42,-25.19,z+.18,1.21,1.21),(xx+2.03,-24.99,z+.21,.62,.66)],'Sun',(0,0,1),12,2.23)
        sweep('Thumb',[(-19.62,-20.15,35.15,2.11,2.18),(-20.04,-22.68,36.92,2.18,2.29),(-21.34,-24.12,37.03,2.2,2.19),(-23.24,-24.06,36.43,1.65,1.81),(-24.17,-24.01,35.91,.78,.88)],'Sun',(0,0,1),14)
    else:
        oval('Fist',(16.32,-18.19,26.83),(6.34,5.54,5.24),'Grip',20,3.18,-12)
        for j in range(4):
            oval('Finger tip',(12.93+j*2.41,-21.85-.26*sin(j),24.98+.25*j),(1.59,2.22,2.14),'Grip',14,2.4,6)
        oval('Thumb',(11.91,-18.62,27.18),(2.31,3.68,2.36),'Grip',16,2.3,-11)
if not neutral:
    part('Staff','骷髅木杖与皮箍',(-25,-22.7,33.6))
    def rod(z):return V((-19.69-.163*z,-22.72+.014*z,z))
    def wrap(name,profile,mat):
        return sweep(name,[(*rod(z),r,r) for z,r in profile],mat,(1,0,0),16,2.24)
    wrap('Walking stick',[(1.06,1.27),(1.48,1.63),(7.85,1.76),(18.77,1.61),(26.43,1.79),(31.24,1.65),(38.41,1.76),(44.67,1.74),(53.45,1.84),(58.55,2.22),(62.03,2.31)],'Oak')
    wrap('Foot collar',[(.25,1.45),(.69,1.83),(4.4,1.91),(5.19,1.64)],'Ironwood')
    wrap('Grip bead',[(25.03,1.48),(25.34,2),(26.15,2.46),(27.44,2.09),(27.82,1.59)],'Umber')
    wrap('Upper lashing',[(46.12,1.69),(46.54,2.86),(48.72,3.14),(50.39,2.48),(50.63,1.82)],'Cuff')
    wrap('Hemp roll',[(50.64,1.75),(51.37,2.75),(52.83,3.08),(54.05,2.94),(54.73,1.75)],'Wrap')
    wrap('Haft socket',[(54.18,1.91),(55.01,2.24),(58.51,2.76),(61.69,2.37)],'Bark')
    for z in [46.54,50.48,54.56]:wrap('Knot',[(z-.35,1.65),(z-.17,2.49),(z+.24,2.43),(z+.47,1.8)],'Cord')
    # Recess the eye sockets into actual bone rather than painting circles on the cranium.
    c=rod(66.95);cx,cy,cz=c
    skull=lathe('Totem skull',[(59.54,4.16,4.82,cx,cy),(60.42,6.31,5.72,cx,cy),(61.87,7.94,6.62,cx,cy),(64,8.55,7.11,cx,cy),(67.14,8.61,7.29,cx,cy),(70.4,7.79,6.58,cx,cy),(72.76,5.89,5.19,cx,cy),(74.19,3.61,3.16,cx,cy),(74.81,1.07,1.12,cx,cy)],'Ivory',32,2.6)
    def subtract(cutter):
        bpy.context.view_layer.objects.active=skull
        m=skull.modifiers.new('Inlay','BOOLEAN');m.operation='DIFFERENCE';m.solver='EXACT';m.object=cutter
        bpy.context.view_layer.update();bpy.ops.object.modifier_apply(modifier=m.name)
        objects.remove(cutter);bpy.data.objects.remove(cutter,do_unlink=True)
    for s in (-1,1):
        p=c+V((3.59*s,-6.49,-.51));subtract(oval('Burin',p,(2.42,2.28,2.77),'Ivory',20,2.16,6*s))
        oval('Hollow eye',p+V((0,.92,0)),(2.32,1.47,2.62),'Ink',20,2.27,6*s)
        oval('Cheek',c+V((s*4.75,-3.94,-4.53)),(2.02,2.04,1.61),'Ivory',16)
    subtract(oval('Burin',c+V((0,-6.55,-3.57)),(1.07,1.76,1.38),'Ivory',14))
    oval('Nose',c+V((0,-5.83,-3.7)),(.94,.79,1.24),'Ink',14)
    box('Maxilla',c+V((0,-3.47,-6.21)),(8.84,4.44,3.48),'Ivory',.91)
    for i in [-1,0,1]:box('Carved tooth',c+V((i*3.11,-4.41,-7.51-.32*abs(i))),(2.33,2.67,3.29),'Ivory',.62,4*i,'Y')
