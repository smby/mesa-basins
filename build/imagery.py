import json, math, requests, io, sys, os
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
R=6378137.0
def merc(lon,lat): return (R*math.radians(lon), R*math.log(math.tan(math.pi/4+math.radians(lat)/2)))
d=json.load(open("data/basins_raw.geojson"))
xs=[];ys=[]
for f in d["features"]:
    g=f["geometry"]
    if not g: continue
    polys=g["coordinates"] if g["type"]=="Polygon" else [r for p in g["coordinates"] for r in p]
    for ring in polys:
        for lon,lat in ring:
            x,y=merc(lon,lat); xs.append(x); ys.append(y)
pad=600
x0,x1,y0,y1=min(xs)-pad,max(xs)+pad,min(ys)-pad,max(ys)+pad
RES=2.4  # mercator metres per pixel (~2 m ground at 33.4N)
T=3600
W=math.ceil((x1-x0)/RES); H=math.ceil((y1-y0)/RES)
nx=math.ceil(W/T); ny=math.ceil(H/T)
W=nx*T; H=ny*T; x1=x0+W*RES; y0=y1-H*RES
json.dump({"x0":x0,"y1":y1,"res":RES,"W":W,"H":H,"T":T,"nx":nx,"ny":ny},open("data/grid.json","w"))
print(W,H,nx,ny,file=sys.stderr)
U="https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage"
os.makedirs("data/tiles",exist_ok=True)
def get(job):
    i,j,rule=job
    fn=f"data/tiles/{rule}_{i}_{j}.png"
    if os.path.exists(fn) and os.path.getsize(fn)>10000: return fn
    bx0=x0+i*T*RES; by1=y1-j*T*RES
    for attempt in range(4):
        try:
            r=requests.get(U,params={"bbox":f"{bx0},{by1-T*RES},{bx0+T*RES},{by1}","bboxSR":3857,"imageSR":3857,"size":f"{T},{T}","format":"png","renderingRule":json.dumps({"rasterFunction":rule}),"interpolation":"RSP_BilinearInterpolation","f":"image"},timeout=300)
            if r.ok and r.headers.get("content-type","").startswith("image"):
                open(fn,"wb").write(r.content); return fn
            print("bad",i,j,rule,r.status_code,r.text[:200],file=sys.stderr)
        except Exception as e: print("err",i,j,rule,e,file=sys.stderr)
    return None
jobs=[(i,j,r) for i in range(nx) for j in range(ny) for r in ("NaturalColor","FalseColorComposite")]
with ThreadPoolExecutor(4) as ex: res=list(ex.map(get,jobs))
print(sum(1 for r in res if r),"of",len(jobs))
