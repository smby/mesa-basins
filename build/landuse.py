# Land uses that rule a basin out for planting, from OpenStreetMap: golf courses, airports, sports pitches, cemeteries
import json, requests, sys
bbox="33.2405,-111.8990,33.4999,-111.5109"
q=f'''[out:json][timeout:120];(
way["leisure"="golf_course"]({bbox});relation["leisure"="golf_course"]({bbox});
way["aeroway"="aerodrome"]({bbox});relation["aeroway"="aerodrome"]({bbox});
way["leisure"="pitch"]({bbox});way["leisure"="track"]({bbox});
way["landuse"="cemetery"]({bbox});relation["landuse"="cemetery"]({bbox});
);out tags geom;'''
import time
els=None
for attempt in range(6):
    for u in ("https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter","https://overpass.private.coffee/api/interpreter"):
        try:
            r=requests.post(u,data={"data":q},timeout=180,headers={"User-Agent":"basin-map-build/1.0"})
            els=r.json()["elements"]; break
        except Exception as e: print(u,getattr(r,"status_code",None) if "r" in dir() else None,str(e)[:80],file=sys.stderr)
    if els is not None: break
    time.sleep(20)
out=[]
for e in els:
    t=e.get("tags",{})
    kind="golf" if t.get("leisure")=="golf_course" else "airport" if t.get("aeroway")=="aerodrome" else "cemetery" if t.get("landuse")=="cemetery" else "pitch"
    rings=[]
    if e["type"]=="way" and "geometry" in e: rings=[[[p["lon"],p["lat"]] for p in e["geometry"]]]
    elif e["type"]=="relation":
        # join outer member ways into rings
        segs=[[[p["lon"],p["lat"]] for p in m["geometry"]] for m in e.get("members",[]) if m["type"]=="way" and m.get("role")!="inner" and "geometry" in m]
        while segs:
            ring=segs.pop(0); grew=True
            while ring[0]!=ring[-1] and grew:
                grew=False
                for k,s in enumerate(segs):
                    if s[0]==ring[-1]: ring+=s[1:]; segs.pop(k); grew=True; break
                    if s[-1]==ring[-1]: ring+=s[::-1][1:]; segs.pop(k); grew=True; break
            rings.append(ring)
    rings=[r for r in rings if len(r)>=4 and r[0]==r[-1]]
    if rings: out.append({"kind":kind,"name":t.get("name"),"sport":t.get("sport"),"rings":rings})
json.dump(out,open("data/landuse.json","w"))
import collections; print(collections.Counter(o["kind"] for o in out)); print([o["name"] for o in out if o["kind"] in("golf","airport","cemetery")])
