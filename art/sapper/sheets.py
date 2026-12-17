"""Build presentation sheets with Python + Pillow. Optional input: original 164x224 screenshot."""
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw, ImageFilter, ImageOps
import sys,os
base=Path(__file__).resolve().parent
fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
reg='msyh.ttc';bold='msyhbd.ttc';mono='consolab.ttf';num='arialbd.ttf'
ink='#332a27';olive='#87513b';rust='#ac592d';line='#c7c6b4';paper='#faf7ec'
def text(x,y,words,size,face=reg,clr=ink,anchor='lm'):
    draw.text((x,y),words,font=ImageFont.truetype(str(fonts/face),size),fill=clr,anchor=anchor)
def rule(x,y,z,v):draw.line((x,y,z,v),fill=line,width=2)
def sheet(w,h,tag,caption):
    global board,draw,W,H
    W,H=w,h
    board=Image.new('RGB',(w,h),paper);draw=ImageDraw.Draw(board)
    for y in range(h):
        k=(y/h)**2
        draw.line((0,y,w,y),fill=tuple(round(a-k*b) for a,b in [(250,15),(248,17),(239,18)]))
    draw.rounded_rectangle((68,46,176,128),radius=12,fill=ink)
    text(122,86,'08',52,num,paper,'mm');text(203,84,'爆破手',52,bold)
    text(408,89,'S A P P E R',26,mono,olive)
    text(w-68,88,tag,32,bold,ink,'rm');rule(68,168,w-68,168)
    rule(68,h-112,w-68,h-112);text(68,h-60,caption,25,reg,olive)
    for j,c in enumerate(['#302e2d','#51545a','#794934','#9c4933','#c49665','#e6ad54']):
        x=w-366+51*j;draw.rounded_rectangle((x,h-73,x+42,h-46),radius=3,fill=c)
def figure(fname,x,top,h,shadow=.68):
    im=Image.open(base/(fname+'.png')).convert('RGBA');im=im.crop(im.getbbox())
    w=round(h*im.width/im.height);im=im.resize((w,h),Image.Resampling.LANCZOS)
    left=int(x-w/2)
    assert left>=0 and left+w<=W
    if shadow:
        k=round(h*shadow);sw=k+int(h*.18);sh=round(h*.16)
        shade=Image.new('L',(sw,sh));d=ImageDraw.Draw(shade)
        d.ellipse(((sw-k)//2,sh*.32,(sw+k)//2,sh*.65),fill=72)
        shade=shade.filter(ImageFilter.GaussianBlur(h*.014))
        off=-.016*h if fname.endswith('Portrait') else 0
        board.paste('#584629',(round(x-sw/2-off),round(top+h-sh/2)-4,round(x-sw/2-off)+sw,round(top+h-sh/2)-4+sh),shade)
    board.paste(im,(left,top),im)
def label(x,y,a,b):
    text(x,y,a,33,bold,ink,'mm');text(x,y+54,b,24,mono,olive,'mm')
def save(s):
    board.save(base/(s+'.png'));print(s,board.size)
for p,t in [('', '展示姿态'),('A_', '空手 A 姿')]:
    sheet(3100,1470,t+'   /   三视图','正交投影     ·     等高排列     ·     背面依据系列风格补全')
    for x in [1060,2040]:rule(x,232,x,1304)
    for x,f,a,b in [(545,'Front','正面','FRONT'),(1550,'Side','侧面','SIDE'),(2555,'Back','背面','BACK')]:
        figure(p+f,x,232,926,.54 if f!='Side' else .38);label(x,1235,a,b)
    save(p+'Views')
sheet(2230,1520,'双姿态   /   POSES','独立分件     ·     纹理内嵌     ·     静态模型，未绑定骨骼')
figure('Portrait',610,220,1020,.52);figure('A_Portrait',1682,220,1020,.52)
rule(1184,223,1184,1357);label(610,1300,'造型展示','26 PARTS   /   51,540 TRIS');label(1682,1300,'空手 A 姿','24 PARTS   /   45,820 TRIS');save('Pair')
if len(sys.argv)>1:
    ref=ImageOps.exif_transpose(Image.open(sys.argv[1])).convert('RGB');assert ref.size==(164,224)
    ref=ref.crop((1,3,154,194));h=900
    sheet(2110,1488,'参考截图   /   模型渲染','按人物高度对齐     ·     左图为低分辨率截图放大，右图为独立三维模型')
    w=round(ref.width*h/175);ref=ref.resize((w,round(ref.height*h/175)),Image.Resampling.LANCZOS)
    board.paste(ref,(543-w//2,209));figure('Portrait',1563,209+round(10*h/175),h,.53)
    rule(1053,212,1053,1322);label(543,1266,'参考截图','REFERENCE');label(1563,1266,'展示版渲染','BLENDER   /   CYCLES');save('Comparison')
