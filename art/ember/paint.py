"""Generate the two wraparound print sheets with Python + Pillow + NumPy."""
from pathlib import Path
import numpy as np
from PIL import Image

out = Path(__file__).parent
W,H = 3072,576
v,u = np.mgrid[0:H,0:W].astype('f')
t = (u/W-.5)*2*np.pi
v = 1-v/(H-1)

def x_at(n, radius):
    return np.sin(t)*radius / (abs(np.sin(t))**n+abs(np.cos(t))**n)**(1/n)

def color(hex):
    return np.array(list(bytes.fromhex(hex)),dtype='f')

def mix(a,b,m):
    return a+(b-a)*np.clip(m,0,1)[:,:,None]

def write(name, pixels):
    Image.fromarray(np.clip(pixels+.5,0,255).astype('uint8')).resize((2048,384), Image.Resampling.LANCZOS).save(out/name)

# The eye edge follows the cheek, including around the outside of the face.
x=x_at(2.52,23.8)
z=50.6+33.4*v
face=mix(color('b37236'),color('e9b75e'),(z-50.5)/7.2)
face=mix(face,color('b27739'),((z-65.5)/6)**2*(z>65.5))
face=mix(face,color('db8847'),np.exp(-((abs(x)-16)/5.4)**2-((z-57.7)/2.6)**2)*.34)
d=((abs(x)-8.37)/2.65)**2+(np.maximum(abs(z-62.22)-2.38,0)/2.62)**2
face=mix(face,color('1e1b14'),(1.04-d)*14*(abs(t)<1.2))
write('Face.png',face)

x=x_at(2.42,25.15)*1.045
y=(v-.564)*17.8
base=mix(color('9a3024'),color('b74834'),.42+.4*v+.12*np.cos(t*4-2*v))
base=mix(base,color('752317'),np.exp(-v*20)*.5+np.exp((v-1)*35)*.24)
for s in [-1,1]:
    dist=.29+.08*np.sin(t*2+.7)+s*.072*t-v
    strength=np.clip((s*t-.48)*.9,0,1)
    base=mix(base,color('762419'),strength*.43*np.exp(-(dist/.036)**2))
    base=mix(base,color('d36244'),strength*.46*np.exp(-((dist-.048)/.045)**2))
# Two sockets and three blunt teeth, traced in the tilted print's own plane.
mask=(abs(x/6.58)**2.15+abs((y-.71)/5.36)**2.15<1)
mask|=((abs(x)<4.48)&(y<0)&(y>-4.74))
for k in (-1,0,1):
    mask|=((abs((x-3.42*k)/1.51)**3+abs((y+4.42)/(1.48 if k else 1.21))**3)<1)
mask &= (((abs(x)-2.46)/1.19)**2+((y-.15)/1.58)**2>1)&(abs(t)<1)
cloth=mix(base,color('f5e5bb'),mask.astype('f'))
rng=np.random.default_rng(144)
cloth+=(rng.normal(0,1.65,t.shape)+np.sin(v*780)*.8)[:,:,None]
write('Band.png',cloth)
