# Flag basins that cannot be planted: share of each basin covered by a golf course, airport, cemetery or sports pitch
import json, math, re, collections, numpy as np
from PIL import Image, ImageDraw
d=json.load(open("data/basins_raw.geojson")); L=json.load(open("data/landuse.json")); own=json.load(open("data/owners.json"))
LAT0=33.4; KX=111320*math.cos(math.radians(LAT0)); KY=110950
def xy(c): return (c[0]*KX, c[1]*KY)
polys=[]
for o in L:
    for r in o["rings"]:
        p=[xy(c) for c in r]; xs=[c[0] for c in p]; ys=[c[1] for c in p]
        polys.append((o["kind"],o.get("name"),p,(min(xs),min(ys),max(xs),max(ys))))
CELL=500; idx=collections.defaultdict(list)
for n,(k,nm,p,bb) in enumerate(polys):
    for i in range(int(bb[0]//CELL),int(bb[2]//CELL)+1):
        for j in range(int(bb[1]//CELL),int(bb[3]//CELL)+1): idx[(i,j)].append(n)
MIN={"golf":0.5,"airport":0.5,"cemetery":0.5,"pitch":0.4}
out={}
for f in d["features"]:
    g=f["geometry"]; pr=f["properties"]
    if not g: continue
    pl=[g["coordinates"]] if g["type"]=="Polygon" else g["coordinates"]
    P=[[[xy(c) for c in r] for r in p] for p in pl]
    xs=[c[0] for p in P for r in p for c in r]; ys=[c[1] for p in P for r in p for c in r]
    bb=(min(xs),min(ys),max(xs),max(ys))
    cand=set()
    for i in range(int(bb[0]//CELL),int(bb[2]//CELL)+1):
        for j in range(int(bb[1]//CELL),int(bb[3]//CELL)+1): cand.update(idx.get((i,j),[]))
    cand=[n for n in cand if polys[n][3][0]<bb[2] and polys[n][3][2]>bb[0] and polys[n][3][1]<bb[3] and polys[n][3][3]>bb[1]]
    kind=None; name=None; share=0
    if cand:
        s=max(0.5,max(bb[2]-bb[0],bb[3]-bb[1])/400)  # metres per pixel
        w=int((bb[2]-bb[0])/s)+2; h=int((bb[3]-bb[1])/s)+2
        def pts(r): return [((c[0]-bb[0])/s,(bb[3]-c[1])/s) for c in r]
        m=Image.new("L",(w,h),0); dr=ImageDraw.Draw(m)
        for p in P:
            for k,r in enumerate(p): dr.polygon(pts(r),fill=1 if k==0 else 0)
        mk=np.asarray(m,bool); tot=mk.sum()
        if tot:
            for kd in ("airport","golf","cemetery","pitch"):
                mm=Image.new("L",(w,h),0); dd=ImageDraw.Draw(mm); nm=None
                for n in cand:
                    if polys[n][0]==kd: dd.polygon(pts(polys[n][2]),fill=1); nm=nm or polys[n][1]
                sh=float((np.asarray(mm,bool)&mk).sum())/tot
                if sh>=MIN[kd]: kind,name,share=kd,nm,sh; break
    if kind is None:  # courses and cemeteries OpenStreetMap has no outline for: go by the parcel owner
        o=own.get(str(pr["OBJECTID"])) or {}
        u=(o.get("OWNER_NAME") or "").upper()
        if not o.get("approx"):
            if re.search(r"GOLF (CLUB|COURSE|PROPERTIES)|COUNTRY CLUB INC|^AMCC INC",u): kind,name,share="golf",None,1.0
            elif "CEMETER" in u: kind,name,share="cemetery",None,1.0
            elif "GATEWAY AIRPORT AUTHORITY" in u: kind,name,share="airport","Mesa Gateway Airport",1.0
    if kind is None and pr["swRETENTION_MAINTBY"]=="PMGAA": kind,name,share="airport","Mesa Gateway Airport",1.0
    if kind: out[str(pr["OBJECTID"])]={"k":kind,"n":name,"s":round(float(share),2),"f":pr["swRETENTION_FACILITYID"],"a":round(pr["SHAPE_Area"]/43560,2)}
json.dump(out,open("data/unfit.json","w"))
c=collections.Counter(v["k"] for v in out.values()); ac=collections.defaultdict(float)
for v in out.values(): ac[v["k"]]+=v["a"]
print(c,{k:round(a) for k,a in ac.items()})
for f in ("SWRB2947","SWRB2490","SWRB8221","SWRB6666","SWRB3758"): print(f,[v for v in out.values() if v["f"]==f])
print(sorted([(v["a"],v["f"],v["k"],v["n"]) for v in out.values()],reverse=True)[:25])
