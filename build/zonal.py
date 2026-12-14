import json, math, sys, numpy as np
TD=sys.argv[1] if len(sys.argv)>1 else "data/tiles"; OUT=sys.argv[2] if len(sys.argv)>2 else "data/zonal.json"
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
R=6378137.0
g=json.load(open("data/grid.json")); x0,y1,RES,T,nx,ny=g["x0"],g["y1"],g["res"],g["T"],g["nx"],g["ny"]
def px(lon,lat):
    x=R*math.radians(lon); y=R*math.log(math.tan(math.pi/4+math.radians(lat)/2))
    return ((x-x0)/RES,(y1-y)/RES)
d=json.load(open("data/basins_raw.geojson"))
B=[]
for f in d["features"]:
    gm=f["geometry"]
    if not gm: continue
    polys=[gm["coordinates"]] if gm["type"]=="Polygon" else gm["coordinates"]
    pp=[[[px(*c) for c in ring] for ring in p] for p in polys]
    allx=[c[0] for p in pp for r in p for c in r]; ally=[c[1] for p in pp for r in p for c in r]
    B.append({"id":f["properties"]["OBJECTID"],"pp":pp,"bb":(min(allx),min(ally),max(allx),max(ally)),"n":0,"s":0.0,"veg":0,"v06":0,"v20":0,"dense":0,"bare":0,"nodata":0,"rgb":np.zeros(3)})
for i in range(nx):
    for j in range(ny):
        ox,oy=i*T,j*T
        sel=[b for b in B if b["bb"][2]>=ox and b["bb"][0]<ox+T and b["bb"][3]>=oy and b["bb"][1]<oy+T]
        if not sel: continue
        fc=np.asarray(Image.open(f"{TD}/FalseColorComposite_{i}_{j}.png").convert("RGB"),dtype=np.float32)
        nc=np.asarray(Image.open(f"{TD}/NaturalColor_{i}_{j}.png").convert("RGB"),dtype=np.float32)
        nd=(fc[:,:,0]-fc[:,:,1])/np.maximum(fc[:,:,0]+fc[:,:,1],1)
        for b in sel:
            ax=max(int(b["bb"][0])-ox,0); ay=max(int(b["bb"][1])-oy,0)
            bx=min(int(b["bb"][2])+2-ox,T); by=min(int(b["bb"][3])+2-oy,T)
            if bx<=ax or by<=ay: continue
            m=Image.new("L",(bx-ax,by-ay),0); dr=ImageDraw.Draw(m)
            for p in b["pp"]:
                for k,ring in enumerate(p):
                    dr.polygon([(c[0]-ox-ax,c[1]-oy-ay) for c in ring],fill=1 if k==0 else 0)
            mk=np.asarray(m,dtype=bool)
            v=nd[ay:by,ax:bx][mk]
            if v.size==0: continue
            b["n"]+=v.size; b["s"]+=float(v.sum()); b["veg"]+=int((v>=0.12).sum()); b["v20"]+=int((v>=0.20).sum()); b["v06"]+=int((v>=0.06).sum()); b["nodata"]+=int((fc[ay:by,ax:bx].sum(axis=2)[mk]==0).sum()); b["dense"]+=int((v>=0.30).sum()); b["bare"]+=int((v<0.05).sum())
            b["rgb"]+=nc[ay:by,ax:bx][mk].sum(axis=0)
        print(i,j,len(sel),flush=True)
out={b["id"]:{"n":b["n"],"ndvi":round(b["s"]/b["n"],3),"veg":round(b["veg"]/b["n"],3),"v20":round(b["v20"]/b["n"],3),"v06":round(b["v06"]/b["n"],3),"nodata":round(b["nodata"]/b["n"],3),"dense":round(b["dense"]/b["n"],3),"bare":round(b["bare"]/b["n"],3)} for b in B if b["n"]>0}
json.dump(out,open(OUT,"w"))
v=np.array([o["ndvi"] for o in out.values()]); print(len(out),"basins; ndvi pct",np.percentile(v,[5,25,50,75,95]).round(3))
vg=np.array([o["veg"] for o in out.values()]); print("veg frac pct",np.percentile(vg,[5,25,50,75,95]).round(3))
