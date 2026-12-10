# Task (prompt): the look of the maps of Central Asia (radar: precipitation, temperature, wind)

Applies to `tools/radar_video.py` (`AREA == 'ca'`) and to every new map of the region made in its likeness.

1. **The regions of Uzbekistan come first, but softly:** 13.5 pt semibold, dark slate ink on white, a thin soft
   orange frame (1 px, half-transparent), rounded corners, a small orange dot in the region, a thin line to it.
   Clear and easy to read, never shouting.
2. **The label sits close to its region:** 1–2.5° from the dot, on the free side (away from the neighbours),
   never at the map edge. Two labels never touch; when they would, move the one with more free room.
   The positions are in `REGIONS` (the last two numbers: lon, lat of the label). After any change, render one frame
   (`--fixture`) and look at Tashkent city / Tashkent region / Jizzax / Sirdaryo and the Fergana valley.
3. **The towns of the other countries are quiet:** 9.5 pt, normal weight, grey ink, no frame, a half-transparent
   white box, a small grey dot. They help to find the place; they do not compete with the regions.
4. **The value is in the label:** `Navoiy +1°`, `Navoiy 4.2` (mm), `Navoiy 5 m/s`. The same colours in the legend as on the map.
5. **Wind — on the level of the best weather services:** the colour is the speed at 10 m as a smooth gradient
   (0 → 26 m/s: pale blue, blue, teal, green, yellow, orange, red, purple), thin white lines on the class edges
   (4, 8, 12, 15, 18, 22 m/s) show the boundaries of the wind's strength, and the wind itself MOVES: ~5000 particles
   carried by the forecast wind with fading tails (no arrows). The labels give the speed of each region.
   The legend: the title with the units, the same gradient with the edges as ticks, and under it the groups —
   light 0–6, moderate 6–10, strong 10–15, very strong 15–22, storm 22+ m/s. Data: `U`, `V` of `wx.npz` (ECMWF, 10 m).
6. The three videos (precipitation, temperature, wind) go to the channel as one album at 08:30; the Russian and
   English albums are behind the buttons.

## Air quality (tools/air_video.py)

- The layout (both parts): Uzbekistan large on the left (no degree labels), the legend inside the map's lower-left
  corner (one row per class), the time inside the map's top-right corner, on the right the list of towns —
  name, a bar in the class colour, the value — changing hour by hour in a fixed order (the worst over 72 hours
  first; the measurements: the dirtiest first). No chart under the map.
- The forecast map: the AQI as a soft field, the towns as a circle with the index in the category's colour and the
  name only (no PM2.5 on the map); the PM2.5 of Tashkent is in the chart's title.
- The legend: six equal boxes in the map's colours with the category names inside, the edges (0, 50, 100, 150,
  200, 300, 500) under the joints, the dust swatch at the end.
- The signature: quiet grey text in the corner, never a dark badge over the map.

## Every video map: nothing may cover anything

- The regions: always the 14 regions of Uzbekistan (one circle at the centre of each, one label) — never districts or
  single stations. A region without data is a grey circle with «—».
- A label goes to its preferred side; if that side touches a circle, another label, the explanation box, the time box,
  the legend or the edge of the map, the next free side is taken (`place_regions` in `tools/air_video.py`).
- A short explanation of what the video shows sits on the video itself, in free space outside Uzbekistan.
- The source and the signature go under the list on the right, never over the map.
- Check: `LAYOUT_CHECK=1 python tools/air_video.py …` prints every pair of texts that overlap; it must print nothing.

## Fog (tools/fog_video.py) — the same layout

The big map filled, inside Uzbekistan only (clipped to its border), with the legend's own colours as layers — clear > 2 km (light green), haze 1–2 km, fog 0.5–1 km, thick fog < 500 m; nothing drawn outside the country, no blobs, rings or dots; on each of the 14 regions a circle with the number
of its districts in fog this hour (green 0, grey some, dark grey 30 % and more); on the right the 14 regions —
«districts in fog / all districts» with a bar, hour by hour, in a fixed order; the legend (visibility) in the lower-left
corner, the time in the upper-right, the explanation on the video. No chart under the map.

## The decades (forecast/dvideo.py, ECMWF EC46) — the same layout

Per decade three scenes: the temperature anomaly (blue … red, −8 … +8 °C), the precipitation in % of normal (brown … green … blue),
the snow — the chance in % in the radar's snow colours (pale lilac … deep violet), with the depth and the days in the list.
Under the map, the legend of the scene in the format «cooler ◄ Anomaly (°C) ► warmer»: the words at the two ends, the title
in the middle, equal boxes, the open ends as arrows, the edges under the joints. The labels of the regions are placed once per
language (fixed zones for the explanation and the time), so they never move between frames.
