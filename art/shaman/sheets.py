"""Build presentation sheets with Python + Pillow. Optional input: original 803x1104 photograph."""
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw, ImageFilter, ImageOps
import sys,os
base=Path(__file__).resolve().parent
fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
reg='msyh.ttc';bold='msyhbd.ttc';mono='consolab.ttf';num='arialbd.ttf'
ink='#332a27';olive='#395970';rust='#964331';line='#c7c6b4';paper='#faf7ec'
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
    text(122,86,'09',52,num,paper,'mm');text(203,84,'萨满',52,bold)
    text(358,89,'S H A M A N',26,mono,olive)
    text(w-68,88,tag,32,bold,ink,'rm');rule(68,168,w-68,168)
    rule(68,h-112,w-68,h-112);text(68,h-60,caption,25,reg,olive)
    for j,c in enumerate(['#392d28','#426482','#807250','#aa4935','#dbac5f','#d6c59f']):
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
rule(1184,223,1184,1357);label(610,1300,'持杖展示','27 PARTS   /   55,422 TRIS');label(1682,1300,'空手 A 姿','26 PARTS   /   47,436 TRIS');save('Pair')
if (base/'Unmasked_Portrait.png').is_file():
    sheet(2230,1520,'面具结构   /   MASK','摘下面具时隐藏木面、骨徽和内衬     ·     保留双眼、束额与羽冠')
    figure('Portrait',568,220,1020,.51);figure('Unmasked_Portrait',1662,220,1020,.51)
    rule(1115,223,1115,1357);label(568,1300,'朱漆面具','CARVED CEDAR');label(1662,1300,'摘下面具','UNMASKED');save('Mask')
if len(sys.argv)>1:
    ref=ImageOps.exif_transpose(Image.open(sys.argv[1])).convert('RGB');assert ref.size==(803,1104)
    ref=ref.crop((77,42,698,859));h=900
    sheet(2110,1488,'参考照片   /   模型渲染','按人物高度对齐     ·     左为参考照片，右为独立建模渲染，背部细节依据系列风格补全')
    w=round(ref.width*h/776);ref=ref.resize((w,round(ref.height*h/776)),Image.Resampling.LANCZOS)
    board.paste(ref,(543-w//2,209));figure('Portrait',1563,209+round(26*h/776),h,.53)
    rule(1053,212,1053,1322);label(543,1266,'参考照片','REFERENCE');label(1563,1266,'展示版渲染','BLENDER   /   CYCLES');save('Comparison')
