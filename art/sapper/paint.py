"""Reproducible, tileable painted iron and woven red fabric. Requires NumPy + Pillow."""
import numpy as np
from PIL import Image
from pathlib import Path
out=Path(__file__).resolve().parent
rng=np.random.default_rng(808)
N=512
y,x=np.indices((N,N))
def noise(k):
    p=np.pad(rng.normal(size=(k,k)).astype('float32'),3,mode='wrap')
    return np.asarray(Image.fromarray(p).resize((N,N),Image.Resampling.BICUBIC,box=(3,3,k+3,k+3)))
def save(name,base,lum,tints):
    data=np.array(base)+lum[:,:,None]+tints
    Image.fromarray(np.clip(data,0,255).astype('uint8')).save(out/(name+'.png'))
a=noise(10);b=noise(36);c=noise(123);grain=noise(512)
patina=np.clip((.52*a+.61*b+.52*c)-.82,0,1)
save('Iron',(78,80,84),4.2*a+3.1*b+3*c+4.4*grain+np.maximum(0,grain-1.85)*20,patina[:,:,None]*[24,10,-1])
twill=2.2*np.sin(2*np.pi*(x*110+y*12)/N)+3.1*np.cos(2*np.pi*(y*138-x*9)/N)+1.6*np.sin(2*np.pi*(x-y)*68/N)
save('Rust',(153,67,50),twill+4.1*noise(8)+3*noise(52)+3.9*noise(512),noise(18)[:,:,None]*[3,0,1])
