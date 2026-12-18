"""Reproducible, tileable rubbed red wood and woven olive fabric. Requires NumPy + Pillow."""
import numpy as np
from PIL import Image
from pathlib import Path
out=Path(__file__).resolve().parent
rng=np.random.default_rng(909)
N=512
y,x=np.indices((N,N))
def noise(k):
    p=np.pad(rng.normal(size=(k,k)).astype('float32'),3,mode='wrap')
    return np.asarray(Image.fromarray(p).resize((N,N),Image.Resampling.BICUBIC,box=(3,3,k+3,k+3)))
def save(name,base,lum,tints):
    data=np.array(base)+lum[:,:,None]+tints
    Image.fromarray(np.clip(data,0,255).astype('uint8')).save(out/(name+'.png'))
a=noise(10);b=noise(36);c=noise(123);grain=noise(512)
grain2=noise(64)
veins=2*np.pi*(x*21/N+.18*a+.075*b+.042*grain2)
wood=2.6*np.sin(veins)+1.7*np.sin(veins*3)+5.2*a+3.6*b+1.8*c+3.1*grain
wear=np.clip(.62*a+.51*b+.49*c+.38*grain-1.55,0,1)
save('Cedar',(170,73,53),wood,wear[:,:,None]*[43,41,26])
weave=2.4*np.sin(2*np.pi*x*154/N)+2.9*np.cos(2*np.pi*y*176/N)+1.9*np.sin(2*np.pi*(x+y)*88/N)
save('Flax',(128,114,80),weave+3.8*noise(7)+3.4*noise(49)+4.5*noise(512),noise(17)[:,:,None]*[2,1,-2])
