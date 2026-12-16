"""Generate the wraparound face and layered linen albedos with Pillow + NumPy."""
from pathlib import Path
from PIL import Image
import numpy as np
D=Path(__file__).parent
v,u=np.mgrid[0:768,0:3072].astype('f');t=(u/3072-.5)*2*np.pi;v=1-v/767

def mix(a,b,w):
    return np.array(a)+(np.array(b)-a)*np.clip(w[:,:,None],0,1)

def save(name,color):
    im=Image.fromarray(np.clip(color+.5,0,255).astype('uint8')).resize((2048,512),Image.Resampling.LANCZOS)
    im.save(D/name)

x=np.abs(20.52*np.sin(t)/(abs(np.sin(t))**2.42+abs(np.cos(t))**2.42)**(1/2.42))
z=45+36*v
skin=mix([174,104,43],[234,182,94],(z-46)/13.6)
skin=mix(skin,[246,206,140],np.exp(-((z-72)/5.4)**2)*.74)
skin=mix(skin,[196,128,56],np.exp(-((z-54.5)/2.5)**2)*.52)
skin=mix(skin,[166,94,38],np.exp(-((x-17.55)/2.9)**2)*.17)
z=z+2.43+.018*np.sin(t)*x
eye=((x-6.92)/2.14)**2+(np.maximum(abs(z-60.9)-2.15,0)/2.1)**2
skin=mix(skin,[24,20,13],(1.03-eye)*26*(abs(t)<1))
# Blunt outer ends, pinched inner points; both brows dip towards the bridge.
f=np.clip((x-3.5)/7.97,0,1);brow=z-(63.81+3.56*f-.2*np.sin(f*np.pi))
mask=np.minimum.reduce([x-3.5-.33*brow,11.47-x+.41*brow,1.41-.53*f-abs(brow)])
skin=mix(skin,[63,37,22],(mask+.06)*11*(abs(t)<1))
save('Frown.png',skin)
# Piece-dyed linen. The broad creases are in the mesh; keep the print low contrast.
weft=np.sin(v*631)*.63+np.sin(t*1005)*.77
base=mix([105,28,23],[166,55,40],.17+.65*v+.09*np.sin(t*4+v*3))
base+=weft[:,:,None]+np.random.default_rng(156).normal(0,1.4,v.shape)[:,:,None]
base+=np.exp(-((v-.929)/.01)**2)[:,:,None]*[11,7,4]
save('Garnet.png',base)
