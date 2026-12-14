import json, math, re, collections
d=json.load(open("data/basins_raw.geojson")); own=json.load(open("data/owners.json"))
z=json.load(open("data/zonal25.json"))   # June 2025, dry season: what is green then is perennial
z23=json.load(open("data/zonal.json"))   # September 2023, just after the monsoon: includes annual grass
unfit=json.load(open("data/unfit.json")) # golf courses, airports, sports fields, cemeteries
VEG="v06"  # bare soil reads about -0.04 on this photo against +0.02 on the 2023 one, so the cut is 0.06 instead of 0.12
CAT={"COM":"city","HOA":"hoa","POA":"hoa","MSD":"school","GSD":"school","DOT":"public","MFC":"public","MAR":"public","PMGAA":"public","ASLD":"public","TOG":"public","SRP":"public","PVT":"private","None":"private","UNK":"private","PropOwner":"lot"}
MAINT={"COM":"City of Mesa","HOA":"Homeowners association","POA":"Property owners association","MSD":"Mesa Public Schools","GSD":"Gilbert Public Schools","DOT":"Arizona Dept. of Transportation","MFC":"Flood Control District of Maricopa County","MAR":"Maricopa County","PMGAA":"Phoenix-Mesa Gateway Airport Authority","ASLD":"Arizona State Land Dept.","TOG":"Town of Gilbert","SRP":"Salt River Project","PVT":"Private owner","None":"Not listed","UNK":"Not listed","PropOwner":"Property owner"}
SMALL={"of","the","and","at","in","for","no"}; KEEP={"LLC","LP","LLP","HOA","INC","II","III","IV","NTT","DMB","BCB","TC","RD","USA","AZ","LDS","ETAL"}
def clean(n):
    n=re.sub(r"\s+"," ",n or "").strip()
    if not n: return None
    u=n.upper()
    if "MESA CITY OF" in u and "PHOENIX" not in u: return "City of Mesa"
    if "PHOENIX CITY OF/MESA CITY OF" in u: return "Cities of Phoenix and Mesa"
    if ("MESA UNIFIED" in u or "MESA UNION" in u or u.startswith("SCHOOL DIST 4")): return "Mesa Public Schools"
    if "GILBERT UNIFIED" in u: return "Gilbert Public Schools"
    if "GILBERT TOWN OF" in u: return "Town of Gilbert"
    if "TRANS" in u and "ARIZONA" in u: return "Arizona Dept. of Transportation"
    if "GATEWAY AIRPORT" in u: return "Phoenix-Mesa Gateway Airport Authority"
    if "FLOOD CONTROL" in u: return "Flood Control District of Maricopa County"
    if u=="MARICOPA COUNTY": return "Maricopa County"
    if "UNITED STATES OF AMERICA" in u: return "United States of America"
    if "LATTER DAY" in u: return "Church of Jesus Christ of Latter-day Saints"
    w=[]
    for k,t in enumerate(re.split(r"(\s|/)",n)):
        T=t.upper()
        if T in KEEP: w.append(T)
        elif T.lower() in SMALL and k>0: w.append(T.lower())
        else: w.append(t.capitalize() if t.strip() and t!="/" else t)
    return "".join(w)
def dp(pts,tol):
    if len(pts)<5: return pts
    keep=[False]*len(pts); keep[0]=keep[-1]=True; st=[(0,len(pts)-1)]
    while st:
        a,b=st.pop(); ax,ay=pts[a]; bx,by=pts[b]; dx,dy=bx-ax,by-ay; L=dx*dx+dy*dy; m=0;mi=-1
        for i in range(a+1,b):
            px,py=pts[i]
            if L==0: dd=(px-ax)**2+(py-ay)**2
            else:
                t=max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L)); dd=(px-ax-t*dx)**2+(py-ay-t*dy)**2
            if dd>m: m=dd;mi=i
        if m>tol*tol: keep[mi]=True; st+= [(a,mi),(mi,b)]
    out=[p for p,k in zip(pts,keep) if k]
    return out if len(out)>=4 else pts
feats=[]; owners={}; olist=[]
for f in d["features"]:
    g=f["geometry"]; p=f["properties"]
    if not g: continue
    oid=p["OBJECTID"]; zz=z.get(str(oid))
    if not zz: continue
    code=p["swRETENTION_MAINTBY"] or "None"; cat=CAT.get(code,"private")
    acres=p["SHAPE_Area"]/43560
    if cat=="lot" and acres>=0.25:
        # too large for a house lot: categorize by the parcel owner instead
        u=((own.get(str(oid)) or {}).get("OWNER_NAME") or "").upper()
        if "MESA CITY OF" in u: cat="city"
        elif "SCHOOL" in u or "INSTITUTE OF TECHNOLOGY" in u or "COLLEGE" in u: cat="school"
        elif re.search(r"ASSOC|\bHOA\b|\bASSN\b|HOMEOWNERS",u): cat="hoa"
        elif re.search(r"AIRPORT AUTH|FLOOD CONTROL|MARICOPA COUNTY|ARIZONA STATE|STATE OF ARIZONA|UNITED STATES|TOWN OF|CITY OF|SALT RIVER PROJECT",u): cat="public"
        else: cat="private"
    veg=zz[VEG]; water=zz["ndvi"]<-0.10  # standing water in the dry season; the cut was -0.04 on the 2023 photo
    k=3 if water else (0 if veg<0.20 else 1 if veg<0.55 else 2)
    bare=0 if water else acres*(1-veg)
    o=own.get(str(oid)) or {}
    if "approx" in o:  # fallback match from the basin outline, not its center
        pub=code in("COM","MSD","GSD","DOT","MFC","MAR","PMGAA","ASLD","TOG","SRP")
        ok=(o.get("ACRES_US") or 0)>=0.5*acres and (not o["approx"] or re.search(r"ASSOC|HOA|ASSN|HOMEOWNERS",o.get("OWNER_NAME","").upper()))
        if pub or not ok: o={}
    name=clean(o.get("OWNER_NAME")) if cat!="lot" else None
    if name is None and cat!="lot": name=MAINT[code] if code in("COM","MSD","GSD","DOT","MFC","MAR","PMGAA","ASLD","TOG","SRP") else None
    oi=-1
    if name:
        if name not in owners: owners[name]=len(olist); olist.append(name)
        oi=owners[name]
    tol=1.2e-5 if acres>0.15 else 2.5e-5
    def simp(poly): return [[[round(x,5),round(y,5)] for x,y in dp(r,tol)] for r in poly]
    coords=simp(g["coordinates"]) if g["type"]=="Polygon" else [simp(pl) for pl in g["coordinates"]]
    ring=g["coordinates"][0] if g["type"]=="Polygon" else max((pl[0] for pl in g["coordinates"]),key=len)
    cx=sum(c[0] for c in ring)/len(ring); cy=sum(c[1] for c in ring)/len(ring)
    ls=p.get("TransReports_vw_Storm_Lastworked_Export_LastServiced")
    pr={"i":oid,"f":p["swRETENTION_FACILITYID"],"m":code,"c":cat,"a":round(acres,3),"v":round(veg*100),"k":k,"b":round(bare,3),"o":oi,"x":round(cx,5),"y":round(cy,5)}
    if ls and ls!="NULL": pr["ls"]=ls[:10]
    uf=unfit.get(str(oid))
    if uf: pr["u"]={"golf":"g","airport":"a","pitch":"s","cemetery":"c"}[uf["k"]]
    old=z23.get(str(oid))
    if old and not water and cat!="lot": pr["g"]=round(old["veg"]*100)
    if cat!="lot":
        if o.get("SITE_ADDRESS") and o["SITE_ADDRESS"].strip(): pr["ad"]=re.sub(r"\s+"," ",o["SITE_ADDRESS"]).strip().title()
        if o.get("APN"): pr["ap"]=o["APN"]
    feats.append({"type":"Feature","id":oid,"properties":pr,"geometry":{"type":g["type"],"coordinates":coords}})
# rank targets
T=[f for f in feats if f["properties"]["c"]!="lot" and f["properties"]["k"]!=3 and f["properties"]["a"]>=0.25 and "u" not in f["properties"]]
T.sort(key=lambda f:-f["properties"]["b"])
for r,f in enumerate(T): f["properties"]["r"]=r+1
for f in T[:180]: f["properties"]["t"]=1
json.dump({"type":"FeatureCollection","features":feats},open("site/basins.json","w"),separators=(",",":"))
ALL=[f["properties"] for f in feats]
P=[p for p in ALL if "u" not in p]  # totals leave out basins that cannot be planted
tot=lambda fn:sum(fn(p) for p in P)
S={"nAll":len(ALL),"unfit":{u:{"n":sum(1 for p in ALL if p.get("u")==u),"acres":round(sum(p["a"] for p in ALL if p.get("u")==u))} for u in "gasc"},"n":len(P),"acres":round(tot(lambda p:p["a"])),"bareAcres":round(tot(lambda p:p["b"])),"nonLot":sum(1 for p in P if p["c"]!="lot"),
   "byClass":{k:{"n":sum(1 for p in P if p["k"]==k),"acres":round(tot(lambda p:p["a"] if p["k"]==k else 0))} for k in range(4)},
   "byCat":{c:{"n":sum(1 for p in P if p["c"]==c),"acres":round(tot(lambda p:p["a"] if p["c"]==c else 0)),"bare":round(tot(lambda p:p["b"] if p["c"]==c else 0))} for c in ["city","hoa","school","public","private","lot"]}}
ag=collections.defaultdict(lambda:[0,0.0,0.0])
for p in P:
    if p["o"]>=0: a=ag[p["o"]]; a[0]+=1; a[1]+=p["a"]; a[2]+=p["b"]
S["owners"]=olist
S["top"]=[{"o":o,"n":v[0],"a":round(v[1],1),"b":round(v[2],1)} for o,v in sorted(ag.items(),key=lambda kv:-kv[1][2])[:40]]
json.dump(S,open("site/summary.json","w"),separators=(",",":"))
json.dump([{"i":f["properties"]["i"],"g":f["geometry"]} for f in T[:180]],open("data/thumb_targets.json","w"))
import os; print(os.path.getsize("site/basins.json")//1024,"KB"); print({k:S[k] for k in ["nAll","unfit","n","acres","bareAcres","nonLot","byClass","byCat"]})
for t in S["top"][:12]: print(olist[t["o"]],t)
for f in T[:8]: print(f["properties"])
