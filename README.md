# Bare basins of Mesa

Interactive map of every stormwater retention basin in Mesa, Arizona, colored by plant cover, with owners.

- `site/` is the whole website: static files, no server code. Upload this folder to any static host.
- `build/` holds the scripts that made the data. Run them from the repo root with the project environment (`.venv/bin/python build/<script>.py`), in this order:
  1. `fetch_basins.py` downloads basins from City of Mesa GIS
  2. `imagery2025.py` downloads the June 7, 2025 USDA NAIP aerial photo from the Microsoft Planetary Computer into `data/tiles25/` (not kept in git). `imagery.py` does the same for the September 2023 photo from USGS into `data/tiles/`.
  3. `zonal.py data/tiles25 data/zonal25.json` measures plant cover in each basin on the 2025 photo; `zonal.py` with no arguments measures the 2023 photo
  4. `owners.py` looks up parcel owners (Maricopa County parcels via the state water department's layer)
  5. `landuse.py` and `unfit.py` flag basins that cannot be planted (golf, airport, sports field, cemetery)
  6. `build_data.py` ranks basins and writes `site/basins.json` and `site/summary.json`
  7. `base_thumbs.py` and `thumbs2025.py` write the basemap images and close-up photos
  8. `sentinel.py` builds the monthly greenness series from Sentinel-2 and writes `site/series.json`. It asks the Planetary Computer for cloud-masked NDVI over Mesa for up to four clear dates a month from January 2019 on (about 380 dates, about 3 GB of downloads, 45 minutes or more). It keeps the scene list in `data/s2_items.json` and one small file per date in `data/s2/` (not kept in git), so a stopped run resumes where it left off and a later run only adds new months. Only basins of half an acre and up with 12 whole 10 m pixels inside the outline get a series; the cutoffs are at the top of the script.

## Photo years

The year control on the map lists the NAIP years the Planetary Computer holds for Mesa and their flight dates (`YEARS` in `site/index.html`). If a new year is published, add it there. The cover numbers and the baked `site/base/` images stay on the 2025 photo until `imagery2025.py` and the steps after it are rerun for the new year.

## Preview locally

    cd site && python3 -m http.server 8000

## Deploy

Pushing to `main` publishes `site/` to GitHub Pages (`.github/workflows/pages.yml`).

To move to Cloudflare Pages instead: `npx wrangler pages deploy site --project-name mesa-basins`. `site/_headers` sets long cache times for the images there and on Netlify.

`LIVE_IMAGERY` in `site/index.html` turns on sharp aerial tiles from the Planetary Computer when zoomed in, and the photo year control. Set it to `false` if the host blocks outside images; the year control is then hidden. The satellite chart on each basin card reads `site/series.json` and works either way.
