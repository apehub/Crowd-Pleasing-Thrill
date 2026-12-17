"""Create the two tileable, muted cotton prints. Run with Python + Pillow + numpy."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pathlib import Path
base=Path(__file__).resolve().parent
rng=np.random.default_rng(7007)
N=512
# Wrapped bicubic samples avoid a visible seam on the back of the cloth.
def noise(n):
    x=np.pad(rng.normal(size=(n,n)).astype('float32'),3,mode='wrap')
    return np.asarray(Image.fromarray(x).resize((N,N),Image.Resampling.BICUBIC,box=(3,3,n+3,n+3)))
x,y=np.meshgrid(np.arange(N),np.arange(N))
for fname,palette in [('Sage',[[89,80,53],[114,102,67],[132,116,78],[146,130,88],[159,139,98]]),('Dust',[[91,81,57],[118,105,74],[144,126,90],[153,135,98],[168,148,110]])]:
    n=noise(10)+.55*noise(21)+.25*noise(35)
    coarse=np.asarray(palette)[np.digitize(n,[-1.25,-.5,.43,1.17])]
    patch=np.asarray(Image.fromarray(coarse.astype('uint8')).filter(ImageFilter.GaussianBlur(1.7)))
    v=noise(6)*4+noise(32)*3+noise(140)*2.8+np.sin((x+y)*np.pi*.5)*1.5+rng.normal(size=(N,N))*3.8
    rgb=patch*.93+np.array(palette[2])*.07+1.19*v[:,:,None]
    Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(base/(fname+'.png'))
