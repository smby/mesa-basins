import json, requests, sys
from concurrent.futures import ThreadPoolExecutor
d=json.load(open("data/basins_raw.geojson"))
U="https://azwatermaps.azwater.gov/arcgis/rest/services/General/Parcels/MapServer/7/query"
def cen(g):
    ring=g["coordinates"][0] if g["type"]=="Polygon" else max((p[0] for p in g["coordinates"]),key=len)
    return sum(c[0] for c in ring)/len(ring), sum(c[1] for c in ring)/len(ring)
import os
prev=json.load(open("data/owners.json")) if os.path.exists("data/owners.json") else {}
# PropOwner basins are mostly house lots; those of a quarter acre or more are looked up too
def want(p): return p["SHAPE_Area"]>=(10890 if p["swRETENTION_MAINTBY"]=="PropOwner" else 4000)
todo=[f for f in d["features"] if f["geometry"] and want(f["properties"]) and str(f["properties"]["OBJECTID"]) not in prev]
print(len(todo),file=sys.stderr)
def q(f):
    lon,lat=cen(f["geometry"])
    for _ in range(3):
        try:
            r=requests.get(U,params={"geometry":f"{lon},{lat}","geometryType":"esriGeometryPoint","inSR":4326,"spatialRel":"esriSpatialRelIntersects","outFields":"APN,OWNER_NAME,SITE_ADDRESS,ACRES_US","returnGeometry":"false","f":"json"},timeout=60).json()
            fs=r.get("features",[])
            return f["properties"]["OBJECTID"], (fs[0]["attributes"] if fs else None)
        except Exception as e: err=e
    return f["properties"]["OBJECTID"], {"error":str(err)}
with ThreadPoolExecutor(8) as ex: res=dict(ex.map(q,todo))
res={**prev,**{str(k):v for k,v in res.items()}}
json.dump(res,open("data/owners.json","w"))
print(sum(1 for v in res.values() if v and "OWNER_NAME" in v),"with owner of",len(res))
