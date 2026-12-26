# python narzedzia/kora.py narzedzia/kora_atlas.png (atlas 2x2 z ImageGen, skany powierzchni bez perspektywy)
import sys
import numpy as np
from PIL import Image,ImageFilter
a=Image.open(sys.argv[1]).convert('RGB')
s=a.width//2
for i,name in enumerate(['brzoza','lipa','jablon','beton']):
    x,y=i%2*s,i//2*s
    b=a.crop((x+6,y+6,x+s-6,y+s-6)).resize((576,576))
    p=np.asarray(b,dtype=float)
    low=np.asarray(b.filter(ImageFilter.GaussianBlur(52))).mean(2)
    p*= (low.mean()/low)[:,:,None]**.7
    # Zakładka z łagodnym przejściem na obu osiach
    for axis in (0,1):
        p=p.swapaxes(0,axis)
        t=(.5-.5*np.cos(np.linspace(0,np.pi,64)))[:,None,None]
        p[:64]=p[:64]*t+p[512:]*(1-t)
        p=p[:512].swapaxes(0,axis)
    p/=p.mean((0,1))
    v=p.mean(2)
    # Jasność wokół 128, składowe chromatyczne zachowują rdzę
    rgb=128+(v[:,:,None]-1)*[145,113,116,226][i]+(p-v[:,:,None])*120
    Image.fromarray(rgb.clip(0,255).astype('uint8')).save('dane/'+name+'.webp',quality=92)
