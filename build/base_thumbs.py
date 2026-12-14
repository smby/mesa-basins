import json, math, io, os, requests, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
R=6378137.0
g=json.load(open("data/grid.json")); x0,y1,RES,T,nx,ny=g["x0"],g["y1"],g["res"],g["T"],g["nx"],g["ny"]
def ll(x,y): return [round(math.degrees(x/R),6), round(math.degrees(2*math.atan(math.exp(y/R))-math.pi/2),6)]
def corners(ax,ay,bx,by): return [ll(ax,ay),ll(bx,ay),ll(bx,by),ll(ax,by)]  # TL,TR,BR,BL in mercator (y down = smaller)
os.makedirs("site/base",exist_ok=True); os.makedirs("site/thumbs",exist_ok=True)
man={"overview":None,"tiles":[]}
ov=Image.new("RGB",(nx*600,ny*600))
for i in range(nx):
    for j in range(ny):
        im=Image.open(f"data/tiles25/NaturalColor_{i}_{j}.png").convert("RGB")
        ov.paste(im.resize((600,600),Image.LANCZOS),(i*600,j*600))
        d=im.resize((2400,2400),Image.LANCZOS); fn=f"base/d_{i}_{j}.jpg"; d.save("site/"+fn,quality=66,optimize=True,progressive=True)
        ax=x0+i*T*RES; ay=y1-j*T*RES
        man["tiles"].append({"u":fn,"c":corners(ax,ay,ax+T*RES,ay-T*RES)})
        print(fn,os.path.getsize("site/"+fn)//1024,flush=True)
ov.save("site/base/overview.jpg",quality=72,optimize=True,progressive=True)
man["overview"]={"u":"base/overview.jpg","c":corners(x0,y1,x0+nx*T*RES,y1-ny*T*RES)}
json.dump(man,open("site/base.json","w"),separators=(",",":"))
# thumbnails: build/thumbs2025.py
