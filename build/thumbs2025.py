# Thumbnails of the top targets from the June 2025 NAIP photo, the same one the cover is measured on
import json, math, os, sys, requests, numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
R=6378137.0
def mx(lon,lat): return (R*math.radians(lon), R*math.log(math.tan(math.pi/4+math.radians(lat)/2)))
def ll(x,y): return (math.degrees(x/R), math.degrees(2*math.atan(math.exp(y/R))-math.pi/2))
items=json.load(open("data/naip2025_items.json"))
tok=requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/naip",timeout=60).json()["token"]
os.makedirs("site/thumbs",exist_ok=True); W,H=720,480
def thumb(t):
    fn=f"site/thumbs/{t['i']}.jpg"
    gm=t["g"]; polys=[gm["coordinates"]] if gm["type"]=="Polygon" else gm["coordinates"]
    P=[[[mx(*c) for c in r] for r in p] for p in polys]
    xs=[c[0] for p in P for r in p for c in r]; ys=[c[1] for p in P for r in p for c in r]
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2; w=(max(xs)-min(xs))*1.35; h=(max(ys)-min(ys))*1.35
    if w/h>W/H: h=w*H/W
    else: w=h*W/H
    bb=(cx-w/2,cy-h/2,cx+w/2,cy+h/2); a0=ll(bb[0],bb[1]); a1=ll(bb[2],bb[3])
    def ov(it):
        b=it["bbox"]; return max(0,min(b[2],a1[0])-max(b[0],a0[0]))*max(0,min(b[3],a1[1])-max(b[1],a0[1]))
    cand=sorted([it for it in items if ov(it)>0],key=ov,reverse=True)
    out=np.zeros((3,H,W),np.uint8)
    for it in cand:
        for attempt in range(4):
            try:
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_TIMEOUT="60",GDAL_HTTP_MAX_RETRY="3"):
                    with rasterio.open(it["href"]+"?"+tok) as src:
                        with WarpedVRT(src,crs="EPSG:3857",transform=from_origin(bb[0],bb[3],w/W,h/H),width=W,height=H,resampling=Resampling.bilinear,nodata=0) as v:
                            a=v.read([1,2,3])
                m=(out.max(axis=0)==0)&(a.max(axis=0)>0); out[:,m]=a[:,m]; break
            except Exception as e: print("err",t["i"],attempt,str(e)[:100],file=sys.stderr,flush=True)
        if (out.max(axis=0)==0).mean()<0.002: break
    if (out.max(axis=0)==0).mean()>0.2: return 0
    im=Image.fromarray(np.moveaxis(out,0,2)); dr=ImageDraw.Draw(im)
    for p in P:
        for ring in p:
            pts=[((c[0]-bb[0])/w*W,(bb[3]-c[1])/h*H) for c in ring]
            dr.line(pts,fill=(20,20,20),width=5); dr.line(pts,fill=(255,170,60),width=2)
    im.save(fn,quality=74,optimize=True); return 1
tt=json.load(open("data/thumb_targets.json")); keep={f"{t['i']}.jpg" for t in tt}
for f in os.listdir("site/thumbs"):
    if f not in keep: os.remove("site/thumbs/"+f)
with ThreadPoolExecutor(6) as ex: ok=sum(ex.map(thumb,tt))
print("thumbs",ok,"of",len(tt))
