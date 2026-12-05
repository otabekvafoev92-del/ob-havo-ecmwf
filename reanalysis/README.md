# 📊 Reanalysis — stage 1 (monthly climate summary, ERA5-Land)

Section of the bot «📊 Реанализ / Reanaliz / Reanalysis». Stage 1: **last completed month**, for **Uzbekistan** and **each of its 14 regions**:
mean temperature, temperature anomaly, precipitation total, precipitation vs normal; map, daily chart, key figures, short conclusion in uz / ru / en.

## Data
| | |
|---|---|
| Source | ERA5-Land, official Copernicus Climate Data Store (C3S/ECMWF); no Open-Meteo, no OpenStreetMap |
| Hourly | `reanalysis-era5-land` (0.1° ≈ 9 km, 1950 → ~5 days ago): `2m_temperature`, `total_precipitation` |
| Normal | `reanalysis-era5-land-monthly-means`, **1991–2020** (the WMO standard normal), same grid, same area-weighting |
| Boundaries | geoBoundaries gbOpen (CC BY 4.0), `prob/geo_admin.json` |
| Licence | «Licence to use Copernicus Products»; every output carries *Contains modified Copernicus Climate Change Service information*. DOI 10.24381/cds.e2161bac |

## Formulas (all thresholds live in `config/settings.py`)
- Kelvin → °C: `T − 273.15`; metres → mm: `×1000`.
- **Precipitation**: ERA5-Land `tp` is an accumulation from 00 UTC (a 00 UTC stamp = the previous 24 h). The code first turns it into hourly increments (`deaccumulate`), then sums per local day. The accumulated field is never summed directly.
- **Day** = Asia/Tashkent calendar day (UTC+5); the model's time axis stays UTC. A month is final only when the day *after* it is in the data (`LATENCY_DAYS = 6`).
- **Area mean** of a territory: each cell weighs *share of the cell inside the polygon × cos(latitude)*; NaN cells are dropped and weights renormalised.
- **Monthly mean temperature** = mean of the daily area-mean temperatures. **Monthly precipitation** = sum of daily area-mean precipitation.
- **Normal** (per territory, per calendar month) = mean over 1991–2020 of the monthly area-mean (precipitation: monthly total).
- **Anomaly** = fact − normal. **% of normal** = fact ÷ normal × 100, shown only if the normal ≥ 5 mm; otherwise the deviation in mm (a tiny normal would give a meaningless percentage).
- «Close to normal»: |anomaly| < 0.5 °C; precipitation 80–120 %. Wet day: area-mean ≥ 1 mm.
- The text states only what the numbers say: no «record» (a full official series is required), no causes.

## Run
```
pip install numpy matplotlib pillow shapely xarray netCDF4 cdsapi pytest
python -m pytest reanalysis/tests -q
python -m reanalysis.jobs.run_month out --fixture --month 2026-11     # synthetic demo, marked «TEST DATA» on every image and text
CDSAPI_KEY=... python -m reanalysis.jobs.run_month out               # real, last completed month
```
Synthetic data are refused for the folder named `publish`, and the workflow publishes the branch `reanalysis` only from a real run; the bot shows the 📊 button only when `index.json` there is `complete` and not `synthetic`.

## What the CDS key needs
1. Free account at <https://cds.climate.copernicus.eu>; on the pages of both datasets press **Accept terms** once.
2. Copy the token from the profile page. 3. GitHub → Settings → Secrets → Actions → `CDSAPI_KEY`. Without it the workflow stops with a clear message and publishes nothing.

## Layout
`config` thresholds · `providers` (cds, fixture) · `download` (lock, retries, integrity check, atomic replace) · `processing` (units, pipeline) · `aggregation` (area weights) · `climatology` (normals) · `statistics` · `charts`, `maps` · `texts` (glossary, captions) · `cache` · `jobs` · `tests`. `worker.js` only receives callbacks, checks `index.json`, and sends the finished files.

## Stage 2 (not done)
wind, pressure, snow, soil moisture, radiation; comparison of regions; video; PDF; monthly auto-publication to the channel.
