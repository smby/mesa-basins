# Bare basins of Mesa

Interactive map of every stormwater retention basin in Mesa, Arizona, colored by plant cover, with owners.

- `site/` is the whole website: static files, no server code. Upload this folder to any static host.
- `build/` holds the scripts that made the data (run in order):
  1. `fetch_basins.py` downloads basins from City of Mesa GIS
  2. `imagery.py` downloads USDA NAIP aerial tiles (about 900 MB, not kept in git)
  3. `zonal.py` measures plant cover in each basin
  4. `owners.py` looks up parcel owners (Maricopa County parcels via the state water department's layer)
  5. `build_data.py` ranks basins and writes `site/basins.json` and `site/summary.json`
  6. `base_thumbs.py` writes the basemap images and close-up photos

## Preview locally

    cd site && python3 -m http.server 8000

## Deploy

Pushing to `main` publishes `site/` to GitHub Pages (`.github/workflows/pages.yml`).

To move to Cloudflare Pages instead: `npx wrangler pages deploy site --project-name mesa-basins`. `site/_headers` sets long cache times for the images there and on Netlify.

`LIVE_IMAGERY` in `site/index.html` turns on sharp USGS aerial tiles when zoomed in. Set it to `false` if the host blocks outside images.
