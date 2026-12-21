# Prompt: the radar tour «World → Asia → Uzbekistan» · 72 hours

Owner's request (22.12.2026): «В радаре показать весь мир, потом приблизить и показать Азию, потом Узбекистан. Когда приблизишься к Узбекистану — снизу динамика. Так же для температуры и ветра. В осадках циклонов не надо.»

## What the viewer sees
One horizontal 16:9 film (1920×1080, 30 fps, ≈ 65 s) for each layer: **precipitation**, **temperature**, **wind**, in Uzbek and Russian.

1. **The whole world · 72 h** (≈ 19 s). The Osmon radar standard: navy header (title, area, local date and time), vertical legend on the left, the seal, the days strip at the bottom. No Tashkent chart here.
2. **The flight to Asia** (≈ 2.5 s). Only the map flies: the last frame of the world zooms smoothly, by the map's own geometry, onto exactly the area the Asia radar shows; the header and the legend change in place; the Asia map fades in where the zoom lands. No jump, no black frame.
3. **Asia · 72 h** (≈ 19 s), the same standard.
4. **The flight to Uzbekistan** (≈ 2.5 s), the same way.
5. **Uzbekistan in detail · 72 h** (≈ 19 s): the «board» — the map with the 14 regions' borders and values, the regions panel and the legend on the right, and **Tashkent's chart at the bottom** (precipitation bars in mm, the temperature line with daily max/min, wind bars in m/s with direction), the cursor on the current hour.

Each part plays its full 72 hours (3-hour steps: each step stands still, then glides to the next).

## Layers
- **Precipitation:** rain and snow in mm / 3 h (the radar scales), clouds, thunderstorms. **No isobars, no H/L centres, no cyclone tracks** — the cyclones have their own film.
- **Temperature:** 2 m temperature in 4 °C classes, the values in the cities / regions.
- **Wind:** 10 m wind speed classes (calm → storm), particles for the direction.

## Sound
Each part keeps its own sound (rain, snow, wind by Tashkent's levels), faded in and out; the flights are quiet.

## Data and build
- ECMWF IFS HRES 0.25° open data (`tools/ecmwf7.py`), the 00 / 12 UTC runs.
- Parts: `radar72w.yml` → `world/`, `asia/` (branch radar72w); `radar.yml` → `b72/` (branch radar). Each `radar.json` records where the map sits in the frame (`mapbox`, `xlim`, `ylim`, `proj`).
- Composer: `tools/radar_tour.py`, workflow `rtour.yml` (runs after either radar build), branch **rtour**: `rtour_<precip|temp|wind>_<uz|ru>.mp4`.
- Bot: Радар menu → row «🌍→🇺🇿 Осадки / Температура / Ветер».

## Checks before publishing
- The zoom lands exactly on the next map (the coasts and the borders do not jump).
- No cyclone elements in the precipitation film.
- Tashkent's chart only in the Uzbekistan part; the days named in full.
- One border line around Uzbekistan; the region labels do not overlap (Fergana below, Andijan to the right).
- Under 50 MB (Telegram upload limit).
