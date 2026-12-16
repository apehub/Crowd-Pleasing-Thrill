"""UV sheets for the western set. Python + Pillow + numpy."""
from pathlib import Path
from PIL import Image
import numpy as np
D=Path(__file__).parent
v,u=np.mgrid[0:640,0:2560].astype('f'); t=(u/2560-.5)*2*np.pi;v=1-v/639
rng=np.random.default_rng(171)
def mix(a,b,w):return np.array(a)+(np.array(b)-a)*np.clip(w[...,None],0,1)
def save(name,a):
    im=Image.fromarray(np.clip(a+.5,0,255).astype('uint8')).resize((2048,512),Image.Resampling.LANCZOS)
    im.save(D/name)
x=np.abs(21.99*np.sin(t)/(abs(np.sin(t))**2.52+abs(np.cos(t))**2.52)**(1/2.52))
z=47+34*v
skin=mix([177,99,42],[235,171,88],(z-48)/10)
skin=mix(skin,[210,142,65],np.clip((z-60)*.1,0,1)*.65)
skin=mix(skin,[212,124,56],.4*np.exp(-((x-14.5)/4.92)**2-((z-60.8)/2.37)**2))
eye=((x-7.76)/2.45)**2+(np.maximum(abs(z-66.62)-2.55,0)/2.44)**2
save('Dusk.png',mix(skin,[24,19,11],(1.035-eye)*20*(abs(t)<1.24)))
# Subtle wear on the felt and a pressed-in streak around the crown.
def cloud(w,h):return np.asarray(Image.fromarray(rng.normal(size=(h,w)).astype('f')).resize((2560,640),Image.Resampling.BICUBIC))
grain=cloud(512,150)*1.8+cloud(40,17)*1.95+cloud(14,10)*2.3
felt=mix([108,64,29],[157,100,47],.43+.3*v+.09*np.cos(t*4-.8)+.21*np.exp(-((v-.805)/.05)**2))
save('Felt.png',felt+grain[...,None])
linen=mix([103,26,17],[166,54,34],.3+.43*v+.08*np.sin(t*5+v*6))
linen+=((.78*np.sin(t*821)+.75*np.sin(v*600)+grain*.53)+10*np.exp(-((v-.933)/.009)**2))[...,None]
save('Bandana.png',linen)
