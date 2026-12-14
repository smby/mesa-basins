# June 2025 NAIP (dry season, before the monsoon) from the Planetary Computer, resampled onto the same grid as imagery.py
import json, math, os, sys, requests, numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import Window
from rasterio.warp import transform_bounds, reproject
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
g=json.load(open("data/grid.json")); x0,y1,RES,T,nx,ny,W,H=g["x0"],g["y1"],g["res"],g["T"],g["nx"],g["ny"],g["W"],g["H"]
items=json.load(open("data/naip2025_items.json"))
tok=requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/naip",timeout=60).json()["token"]
os.makedirs("data/tiles25",exist_ok=True)
tr=from_origin(x0,y1,RES,RES)
def one(it):
    fn=f"data/tiles25/q_{it['id']}.npz"
    if os.path.exists(fn): return it["id"],1
    for attempt in range(5):
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_MAX_RETRY="4",GDAL_HTTP_RETRY_DELAY="2",GDAL_HTTP_TIMEOUT="60",GDAL_HTTP_CONNECTTIMEOUT="20",GDAL_HTTP_LOW_SPEED_TIME="30",GDAL_HTTP_LOW_SPEED_LIMIT="1000"):
                with rasterio.open(it["href"]+"?"+tok) as src:
                    l,b,r,t=transform_bounds(src.crs,"EPSG:3857",*src.bounds)
                    c0=max(0,int((l-x0)/RES)); c1=min(W,int(math.ceil((r-x0)/RES))); r0=max(0,int((y1-t)/RES)); r1=min(H,int(math.ceil((y1-b)/RES)))
                    if c1<=c0 or r1<=r0: return it["id"],0
                    raw=src.read(out_shape=(4,src.height//4,src.width//4),resampling=Resampling.average)  # served from the file's 2.4 m overview
                    st=src.transform*src.transform.scale(src.width/raw.shape[2],src.height/raw.shape[1]); scrs=src.crs
            a=np.zeros((4,r1-r0,c1-c0),np.uint8)
            reproject(raw,a,src_transform=st,src_crs=scrs,dst_transform=from_origin(x0+c0*RES,y1-r0*RES,RES,RES),dst_crs="EPSG:3857",resampling=Resampling.bilinear,src_nodata=0,dst_nodata=0)
            np.savez_compressed(fn+".tmp.npz",a=a,w=np.array([c0,r0,c1,r1])); os.replace(fn+".tmp.npz",fn)
            return it["id"],1
        except Exception as e: print("err",it["id"],attempt,str(e)[:120],file=sys.stderr,flush=True)
    return it["id"],-1
with ThreadPoolExecutor(3) as ex:
    res=list(ex.map(one,items))
    for n,(i,k) in enumerate(res): print(n+1,len(items),i,k,flush=True)
if any(k<0 for _,k in res): sys.exit("some tiles failed; run again to resume")
mm=np.zeros((4,H,W),np.uint8)
for it in items:
    fn=f"data/tiles25/q_{it['id']}.npz"
    if not os.path.exists(fn): continue
    z=np.load(fn); a=z["a"]; c0,r0,c1,r1=z["w"]; ok=a.max(axis=0)>0
    for k in range(4):
        s=mm[k,r0:r1,c0:c1]; s[ok]=a[k][ok]
for i in range(nx):
    for j in range(ny):
        a=mm[:,j*T:(j+1)*T,i*T:(i+1)*T]
        Image.fromarray(np.dstack([a[0],a[1],a[2]])).save(f"data/tiles25/NaturalColor_{i}_{j}.png")
        Image.fromarray(np.dstack([a[3],a[0],a[1]])).save(f"data/tiles25/FalseColorComposite_{i}_{j}.png")
print("empty fraction",float((mm[0][::8,::8]==0).mean()))
