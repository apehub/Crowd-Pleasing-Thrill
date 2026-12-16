"""UV sheets for the field doctor. Run with Python, Pillow and NumPy."""
from pathlib import Path
from PIL import Image
import numpy as np
D=Path(__file__).resolve().parent
v,u=np.mgrid[0:768,0:3072].astype('f');t=(u/3072-.5)*2*np.pi;v=1-v/767
def mix(a,b,w):
    return np.array(a)+(np.array(b)-a)*np.clip(w[:,:,None],0,1)
def save(name,color):
    im=Image.fromarray(np.clip(color+.5,0,255).astype('uint8')).resize((2048,512),Image.Resampling.LANCZOS)
    im.save(D/name)
x=24.33*np.sin(t)/(abs(np.sin(t))**2.55+abs(np.cos(t))**2.55)**(1/2.55)
z=49+36*v
face=mix([183,117,56],[234,189,110],(z-49)/10)
face=mix(face,[207,148,72],np.clip((z-71)/10,0,1))
face=mix(face,[227,139,82],.52*np.exp(-((abs(x)-15.5)/5.1)**2-((z-60.65)/2.23)**2))
# The pupils are closer together than the round rims, and follow the cheeks.
d=((abs(x)-6.64)/2.07)**2+(np.maximum(abs(z-65.52)-1.85,0)/2.2)**2
face=mix(face,[30,26,20],(1.04-d)*13*(abs(t)<1.22))
save('Eyes.png',face)
# Low contrast, broad swept locks with darker roots, not individual flyaways.
flow=t*11-3.2*v+1.2*np.sin(t+.3)*np.sin(v*np.pi)
light=.4+.42*np.sin(v*np.pi)+.04*np.cos(flow)+.031*np.sin(2*flow)-.32*np.exp(-v*14)
light-=.115*np.maximum(0,np.cos(flow+.4))**12
light+=.06*np.maximum(0,np.sin(flow*3+.2))**9
hair=mix([110,70,28],[223,190,103],light)
save('Wheat.png',hair)
