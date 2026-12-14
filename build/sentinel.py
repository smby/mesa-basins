# Monthly greenness per basin from Sentinel-2 L2A (10 m) on the Planetary Computer.
# Run from the repo root after build_data.py:  .venv/bin/python build/sentinel.py
# Cached and resumable: the scene list is kept in data/s2_items.json and one small file per scene date in data/s2/.
# Needs about 3 GB of downloads in all; every request has a timeout and is retried.
# Writes site/series.json (monthly NDVI x100 per qualifying basin, plus dry-season and post-monsoon summaries).
import io, json, math, os, sys, time, datetime, requests, numpy as np
from rasterio.warp import transform as warp_xy
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw

START = (2019, 1)          # first month of the series
MIN_ACRES = 0.5            # basins smaller than this are skipped
MIN_PIX = 12               # 10 m pixels that must lie fully inside the polygon
PER_MONTH = 4              # clearest scene dates kept per month
MAX_CLOUD = 50             # scene-level cloud percentage above which a date is not used
CLEAR = (4, 5, 6, 7)       # SCL classes kept: vegetation, bare soil, water, unclassified
MIN_CLEAR = 0.8            # share of a basin's pixels that must be clear for a date to count
SS = 5                     # supersampling used to decide "fully inside"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
LIMIT = int(os.environ.get("S2_LIMIT", "0"))  # for a trial run: only this many dates

G = json.load(open("site/basins.json"))["features"]

# ---- grid: UTM zone 12N, aligned to the Sentinel-2 10 m grid
def utm(coords):
    xs, ys = warp_xy("EPSG:4326", "EPSG:32612", [c[0] for c in coords], [c[1] for c in coords])
    return list(zip(xs, ys))
allx = [f["properties"]["x"] for f in G]; ally = [f["properties"]["y"] for f in G]
BBOX = [min(allx) - 0.01, min(ally) - 0.01, max(allx) + 0.01, max(ally) + 0.01]
cs = utm([(BBOX[0], BBOX[1]), (BBOX[0], BBOX[3]), (BBOX[2], BBOX[1]), (BBOX[2], BBOX[3])])
E0 = math.floor(min(c[0] for c in cs) / 10) * 10; N1 = math.ceil(max(c[1] for c in cs) / 10) * 10
W = int((math.ceil(max(c[0] for c in cs) / 10) * 10 - E0) / 10); H = int((N1 - math.floor(min(c[1] for c in cs) / 10) * 10) / 10)

# ---- basin masks: pixels whose whole 10 m square is inside the polygon
def masks():
    out = []
    for f in G:
        p = f["properties"]
        if p["a"] < MIN_ACRES: continue
        gm = f["geometry"]; polys = [gm["coordinates"]] if gm["type"] == "Polygon" else gm["coordinates"]
        pp = [[[((x - E0) / 10, (N1 - y) / 10) for x, y in utm(ring)] for ring in poly] for poly in polys]
        xs = [c[0] for poly in pp for r in poly for c in r]; ys = [c[1] for poly in pp for r in poly for c in r]
        ax, ay = int(math.floor(min(xs))), int(math.floor(min(ys))); bx, by = int(math.ceil(max(xs))), int(math.ceil(max(ys)))
        if ax < 0 or ay < 0 or bx > W or by > H or bx <= ax or by <= ay: continue
        m = Image.new("L", ((bx - ax) * SS, (by - ay) * SS), 0); dr = ImageDraw.Draw(m)
        for poly in pp:
            for k, ring in enumerate(poly):
                dr.polygon([((c[0] - ax) * SS, (c[1] - ay) * SS) for c in ring], fill=1 if k == 0 else 0)
        a = np.asarray(m, dtype=np.uint8).reshape(by - ay, SS, bx - ax, SS).min(axis=(1, 3)).astype(bool)
        rr, cc = np.nonzero(a)
        out.append((p["i"], p["f"], p["a"], (rr + ay) * W + (cc + ax)))
    return out
ALL = masks()
B = [b for b in ALL if len(b[3]) >= MIN_PIX]
print(f"grid {W}x{H} at 10 m; basins of {MIN_ACRES} acre and up: {len(ALL)}; with {MIN_PIX}+ interior pixels: {len(B)}", flush=True)
IDX = np.concatenate([b[3] for b in B]); OFF = np.cumsum([0] + [len(b[3]) for b in B])

# ---- scene list, cached by month
def months():
    t = datetime.date.today(); y, m = START
    while (y, m) <= (t.year, t.month):
        yield y, m
        m += 1
        if m == 13: y, m = y + 1, 1
def search(y, m):
    last = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).day
    body = {"collections": ["sentinel-2-l2a"], "bbox": BBOX, "datetime": f"{y}-{m:02d}-01T00:00:00Z/{y}-{m:02d}-{last}T23:59:59Z", "limit": 200}
    feats = []
    while True:
        for attempt in range(5):
            try:
                j = requests.post(STAC, json=body, timeout=60).json(); break
            except Exception as e:
                print("search retry", y, m, str(e)[:80], file=sys.stderr, flush=True); time.sleep(3)
        else: sys.exit("search failed; run again to resume")
        feats += j["features"]
        nx = [l for l in j.get("links", []) if l["rel"] == "next"]
        if not nx: break
        body = nx[0]["body"]
    by = {}
    for f in feats:
        p = f["properties"]
        by.setdefault(p["datetime"][:10], []).append({"id": f["id"], "cloud": p["eo:cloud_cover"], "base": p.get("s2:processing_baseline", "00.00"),
            "x0": f["assets"]["B04"]["proj:transform"][2], "y1": f["assets"]["B04"]["proj:transform"][5]})
    ds = sorted(by, key=lambda d: max(i["cloud"] for i in by[d]))
    return {d: by[d] for d in ds[:PER_MONTH] if max(i["cloud"] for i in by[d]) <= MAX_CLOUD}
IF = "data/s2_items.json"
items = json.load(open(IF)) if os.path.exists(IF) else {}
today = datetime.date.today()
for y, m in months():
    k = f"{y}-{m:02d}"
    if k in items and items[k].get("final"): continue
    items[k] = {"dates": search(y, m), "final": (y, m) != (today.year, today.month)}
    json.dump(items, open(IF, "w")); print("searched", k, len(items[k]["dates"]), flush=True)
DATES = sorted((d, its) for k in items for d, its in items[k]["dates"].items())
if LIMIT: DATES = DATES[::max(1, len(DATES) // LIMIT)][:LIMIT]
print(len(DATES), "scene dates", flush=True)

# ---- per date: ask the Planetary Computer data API for NDVI over the Mesa window, already cloud-masked, as an 8-bit image.
# Reading the raw bands instead means about 50 MB per date; this is about 8 MB. Pixel value = NDVI * 180 + 70, 0 = masked.
CROP = "https://planetarycomputer.microsoft.com/api/data/v1/item/crop/"
CHUNK = 1024               # the API returns at most 2048 pixels on a side
def expr(off):
    ok = "(SCL>%.1f)&(SCL<%.1f)&(B04+B08>%d)" % (min(CLEAR) - 0.5, max(CLEAR) + 0.5, 2 * off + 100)
    return "where(%s,(B08-B04)/(B08+B04-%d)*180+70,0)" % (ok, 2 * off)
def strip(it, c0, r0, c1, r1):
    bb = f"{E0 + c0 * 10},{N1 - r1 * 10},{E0 + c1 * 10},{N1 - r0 * 10}"
    q = {"collection": "sentinel-2-l2a", "item": it["id"], "expression": expr(1000 if it["base"] >= "04.00" else 0),   # ESA added 1000 to every value from January 2022
         "asset_as_band": "true", "coord_crs": "epsg:32612", "dst_crs": "epsg:32612", "resampling": "nearest", "rescale": "0,255"}
    for attempt in range(6):
        try:
            r = requests.get(f"{CROP}{bb}/{c1 - c0}x{r1 - r0}.png", params=q, timeout=(20, 180))
            if r.status_code == 200:
                a = np.asarray(Image.open(io.BytesIO(r.content)))
                if a.ndim == 3: a = np.where(a[..., -1] > 0, a[..., 0], 0) if a.shape[2] in (2, 4) else a[..., 0]
                if a.shape != (r1 - r0, c1 - c0): raise ValueError("shape %s" % (a.shape,))
                return a
            if r.status_code == 404 and "outside" in r.text.lower(): return np.zeros((r1 - r0, c1 - c0), np.uint8)
            raise ValueError("http %d %s" % (r.status_code, r.text[:100]))
        except Exception as e:
            print("retry", it["id"][-40:], attempt, str(e)[:120], file=sys.stderr, flush=True); time.sleep(3 + 4 * attempt)
    raise RuntimeError("strip failed")
POOL = ThreadPoolExecutor(int(os.environ.get("S2_THREADS", "6")))
def one(job):
    d, its = job; fn = f"data/s2/{d}.npz"
    if os.path.exists(fn): return d, 1
    try:
        img = np.zeros((H, W), np.uint8)
        for it in its:
            # the part of the Mesa window that this 110 km tile covers
            c0 = max(0, round((it["x0"] - E0) / 10)); c1 = min(W, round((it["x0"] + 109800 - E0) / 10))
            r0 = max(0, round((N1 - it["y1"]) / 10)); r1 = min(H, round((N1 - it["y1"] + 109800) / 10))
            if c1 <= c0 or r1 <= r0: continue
            if (img[r0:r1, c0:c1][::7, ::7] > 0).mean() > 0.999: continue   # an earlier item already filled this part
            parts = [(ca, ra, min(c1, ca + CHUNK), min(r1, ra + CHUNK)) for ra in range(r0, r1, CHUNK) for ca in range(c0, c1, CHUNK)]
            for (ca, ra, cb, rb), a in zip(parts, POOL.map(lambda q: strip(it, *q), parts)):
                v = img[ra:rb, ca:cb]; m = v == 0; v[m] = a[m]
        px = img.ravel()[IDX]; ok = px > 0
        nd = np.where(ok, (px.astype(np.float32) - 69.5) / 180, 0)   # the API rounds down
        sums = np.add.reduceat(nd, OFF[:-1]); cnt = np.add.reduceat(ok.astype(np.int32), OFF[:-1]); tot = np.diff(OFF)
        mean = np.where(cnt > 0, sums / np.maximum(cnt, 1), np.nan).astype(np.float32)
        np.savez_compressed(fn + ".tmp.npz", ids=np.array([b[0] for b in B]), nd=mean, clear=(cnt / tot).astype(np.float32))
        os.replace(fn + ".tmp.npz", fn)
        return d, 1
    except Exception as e:
        print("err", d, str(e)[:160], file=sys.stderr, flush=True)
        return d, -1
os.makedirs("data/s2", exist_ok=True)
with ThreadPoolExecutor(int(os.environ.get("S2_DATES", "2"))) as ex:
    res = []
    for n, (d, k) in enumerate(ex.map(one, DATES)):
        res.append(k); print(n + 1, len(DATES), d, k, flush=True)
if any(k < 0 for k in res): sys.exit("some dates failed; run again to resume")

# ---- monthly median of the dates where the basin was clear
ids = [b[0] for b in B]; pos = {i: n for n, i in enumerate(ids)}
MONTHS = [f"{y}-{m:02d}" for y, m in months()]
while MONTHS and not any(d.startswith(MONTHS[-1]) for d, _ in DATES): MONTHS.pop()
mi = {m: n for n, m in enumerate(MONTHS)}
stack = {m: [] for m in MONTHS}
for d, _ in DATES:
    z = np.load(f"data/s2/{d}.npz")
    if list(z["ids"]) != ids: sys.exit(f"data/s2/{d}.npz was made with a different basin list; delete data/s2 and run again")
    stack[d[:7]].append(np.where(z["clear"] >= MIN_CLEAR, z["nd"], np.nan))
import warnings; warnings.simplefilter("ignore")
M = np.full((len(ids), len(MONTHS)), np.nan, np.float32)
for m in MONTHS:
    if stack[m]: M[:, mi[m]] = np.nanmedian(np.stack(stack[m]), axis=0)
mon = np.array([int(m[5:]) for m in MONTHS])
dry = np.nanmedian(M[:, (mon == 5) | (mon == 6)], axis=1)     # May and June, before the monsoon
yrs = np.array([int(m[:4]) for m in MONTHS])
# August to October, after monsoon rain: the greenest of the three months in each year, then the middle year.
# The rain comes in a different month each year, so a plain median of the three months would hide the rise.
wet = np.nanmedian(np.stack([np.nanmax(M[:, (yrs == y) & (mon >= 8) & (mon <= 10)], axis=1) for y in sorted(set(yrs)) if ((yrs == y) & (mon >= 8) & (mon <= 10)).any()]), axis=0)
def q(v): return None if not np.isfinite(v) else int(round(float(v) * 100))
out = {"start": MONTHS[0], "months": len(MONTHS), "minAcres": MIN_ACRES, "minPix": MIN_PIX, "scenes": len(DATES), "b": {}}
for n, b in enumerate(B):
    out["b"][str(b[0])] = {"n": int(len(b[3])), "d": q(dry[n]), "w": q(wet[n]), "s": [q(v) for v in M[n]]}
json.dump(out, open("site/series.json", "w"), separators=(",", ":"))
print("wrote site/series.json:", len(B), "basins,", len(MONTHS), "months", MONTHS[0], "to", MONTHS[-1], "; missing month values", float(np.isnan(M).mean().round(3)))
