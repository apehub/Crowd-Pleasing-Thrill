"""Hand-traced ink, paper fibre and dust. Run with Python, numpy and Pillow."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

root=Path(__file__).parent
rng=np.random.default_rng(7265)
n=1536

def noise(x,y):
    a=rng.normal(size=(y,x)).astype('f')
    return np.asarray(Image.fromarray(a).resize((n,n),Image.Resampling.BICUBIC))

def save(a,name):
    image=Image.fromarray(np.clip(a+.5,0,255).astype('uint8')).resize((1024,1024),Image.Resampling.LANCZOS)
    image.quantize(128,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE).save(root/(name+'.png'))

y,x=np.mgrid[:n,:n].astype('f')/n
# Rectified print. Coordinates correspond to the 67 by 71 pixel front panel.
mask=Image.new('L',(n,n));pen=ImageDraw.Draw(mask)
def xy(a,b):return (round(a*n/67),round(b*n/71))
def oval(a,b,w,h,ink=255):pen.ellipse([xy(a-w,b-h),xy(a+w,b+h)],fill=ink)
for side in (-1,1):
    def m(x,y):return xy(33.15+side*x,y)
    pen.line([m(-11.6,33.9),m(11.3,45.3)],255,round(n*.043))
    for a,b in [(11.5,44.5),(10.45,46.6),(-11.5,34.9),(-10.55,32.95)]:oval(33.15+side*a,b,1.79,1.75)
oval(33.1,20.45,11.15,10.67)
pen.rounded_rectangle([xy(26.7,23.8),xy(39.5,32.5)],radius=44,fill=255)
for a in (28.4,33.1,37.8):
    pen.rounded_rectangle([xy(a-1.55,30),xy(a+1.55,35.4)],radius=24,fill=255)
for a in (28.9,37.3):oval(a,22.48,2.34,3.07,0)
pen.polygon([xy(33.1,25.8),xy(31.55,28.07),xy(34.65,28.07)],fill=0)
mask=mask.resize((round(n*1.094),n),Image.Resampling.BICUBIC)
left=(mask.width-n)//2
mask=mask.crop((left,-31,left+n,n-31)).filter(ImageFilter.GaussianBlur(2.2));m=np.asarray(mask)/255
# Edge abrasion, sparse offset speckling, broad tonal variations, vertical kraft grain.
grain=noise(n,n)*3.1+noise(530,105)*1.72+noise(150,46)*1.8+noise(11,11)*2.5+noise(5,4)*3
border=np.minimum.reduce([x,1-x,y,1-y]);grain+=np.exp(-border*58)*12
for a,b,w,ang in [(.027,.6,.3,.035),(.974,.3,.19,-.026),(.089,.91,.14,-.8),(.86,.04,.11,-1.35)]:
    d=x-a-(y-b)*ang
    grain+=(np.exp(-((d-.003)/.003)**2)*12-np.exp(-(d/.003)**2)*17)*np.exp(-((y-b)/w)**2)
fleck=np.clip((noise(650,680)+noise(160,150)*.4-1.92)*.68,0,1)
grain+=fleck*15
kraft=np.array([172,116,58])+grain[:,:,None]*[1,.88,.6]
save(kraft,'Kraft')
ink=np.array([55,40,28])+grain[:,:,None]*.68
save(kraft+(ink-kraft)*(m*(.94-.54*fleck))[:,:,None],'Mark')
# Cape coordinates: u follows the hem and v runs from shoulder to the floor.
linen=noise(7,10)*3+noise(100,115)*1.9+noise(n,n)*2
linen+=-22*y**4-16*np.exp(-np.minimum(x,1-x)*45)+fleck*11
linen+=9*np.exp(-((y-.958)/.0033)**2)-13*np.exp(-((y-.949)/.0027)**2)
cloth=np.array([183,83,40])+linen[:,:,None]*[1,.74,.4]
save(cloth,'Sienna')
