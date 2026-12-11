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
        im=Image.open(f"data/tiles/NaturalColor_{i}_{j}.png").convert("RGB")
        ov.paste(im.resize((600,600),Image.LANCZOS),(i*600,j*600))
        d=im.resize((2400,2400),Image.LANCZOS); fn=f"base/d_{i}_{j}.jpg"; d.save("site/"+fn,quality=66,optimize=True,progressive=True)
        ax=x0+i*T*RES; ay=y1-j*T*RES
        man["tiles"].append({"u":fn,"c":corners(ax,ay,ax+T*RES,ay-T*RES)})
        print(fn,os.path.getsize("site/"+fn)//1024,flush=True)
ov.save("site/base/overview.jpg",quality=72,optimize=True,progressive=True)
man["overview"]={"u":"base/overview.jpg","c":corners(x0,y1,x0+nx*T*RES,y1-ny*T*RES)}
json.dump(man,open("site/base.json","w"),separators=(",",":"))
# thumbs
U="https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage"
def mx(lon,lat): return (R*math.radians(lon), R*math.log(math.tan(math.pi/4+math.radians(lat)/2)))
def thumb(t):
    fn=f"site/thumbs/{t['i']}.jpg"
    if os.path.exists(fn): return 1
    gm=t["g"]; polys=[gm["coordinates"]] if gm["type"]=="Polygon" else gm["coordinates"]
    P=[[[mx(*c) for c in r] for r in p] for p in polys]
    xs=[c[0] for p in P for r in p for c in r]; ys=[c[1] for p in P for r in p for c in r]
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2; w=(max(xs)-min(xs))*1.35; h=(max(ys)-min(ys))*1.35
    W,H=720,480
    if w/h>W/H: h=w*H/W
    else: w=h*W/H
    bb=(cx-w/2,cy-h/2,cx+w/2,cy+h/2)
    for _ in range(4):
        try:
            r=requests.get(U,params={"bbox":",".join(map(str,bb)),"bboxSR":3857,"imageSR":3857,"size":f"{W},{H}","format":"jpgpng","renderingRule":json.dumps({"rasterFunction":"NaturalColor"}),"f":"image"},timeout=120)
            if r.ok and r.headers.get("content-type","").startswith("image"):
                im=Image.open(io.BytesIO(r.content)).convert("RGB"); dr=ImageDraw.Draw(im)
                for p in P:
                    for ring in p:
                        pts=[((c[0]-bb[0])/w*W,(bb[3]-c[1])/h*H) for c in ring]
                        dr.line(pts,fill=(20,20,20),width=5); dr.line(pts,fill=(255,170,60),width=2)
                im.save(fn,quality=74,optimize=True); return 1
        except Exception as e: pass
    return 0
tt=json.load(open("data/thumb_targets.json"))
with ThreadPoolExecutor(6) as ex: ok=sum(ex.map(thumb,tt))
print("thumbs",ok,"of",len(tt))
