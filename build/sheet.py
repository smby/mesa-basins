import json, math, random
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
R=6378137.0
g=json.load(open("data/grid.json")); x0,y1,RES,T=g["x0"],g["y1"],g["res"],g["T"]
z=json.load(open("data/zonal.json")); d=json.load(open("data/basins_raw.geojson"))
random.seed(3)
F=[f for f in d["features"] if f["properties"]["SHAPE_Area"]>30000 and f["properties"]["swRETENTION_MAINTBY"] in("HOA","COM","MSD","DOT")]
F.sort(key=lambda f:z[str(f["properties"]["OBJECTID"])]["veg"])
pick=[F[int(k*(len(F)-1)/23)] for k in range(24)]
S=220; sheet=Image.new("RGB",(6*S,4*S))
cache={}
def tile(i,j):
    if (i,j) not in cache: cache.clear(); cache[(i,j)]=Image.open(f"data/tiles/NaturalColor_{i}_{j}.png").convert("RGB")
    return cache[(i,j)]
for k,f in enumerate(pick):
    ring=f["geometry"]["coordinates"][0] if f["geometry"]["type"]=="Polygon" else f["geometry"]["coordinates"][0][0]
    P=[((R*math.radians(lo)-x0)/RES,(y1-R*math.log(math.tan(math.pi/4+math.radians(la)/2)))/RES) for lo,la in ring]
    cx=sum(p[0] for p in P)/len(P); cy=sum(p[1] for p in P)/len(P); h=90
    i,j=int(cx//T),int(cy//T); t=tile(i,j)
    box=(int(cx-i*T-h),int(cy-j*T-h),int(cx-i*T+h),int(cy-j*T+h))
    c=t.crop(box).resize((S,S)); dr=ImageDraw.Draw(c)
    dr.line([((p[0]-i*T-box[0])*S/(2*h),(p[1]-j*T-box[1])*S/(2*h)) for p in P],fill=(255,80,0),width=1)
    zz=z[str(f["properties"]["OBJECTID"])]
    dr.text((4,4),f"veg {zz['veg']:.2f} dense {zz['dense']:.2f} ndvi {zz['ndvi']:.2f}",fill=(255,255,0))
    sheet.paste(c,((k%6)*S,(k//6)*S))
sheet.save("data/sheet.jpg",quality=85)
