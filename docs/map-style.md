# Task (prompt): the look of the maps of Central Asia (radar: precipitation, temperature, wind)

Applies to `tools/radar_video.py` (`AREA == 'ca'`) and to every new map of the region made in its likeness.

1. **The regions of Uzbekistan come first.** Their labels are the boldest thing on the map: 14.5 pt, heavy, dark ink
   on white, an orange frame 1.8 px, an orange dot 6.5 px in the region, a short orange line to it.
2. **The label sits close to its region:** 1–2.5° from the dot, on the free side (away from the neighbours),
   never at the map edge. Two labels never touch; when they would, move the one with more free room.
   The positions are in `REGIONS` (the last two numbers: lon, lat of the label). After any change, render one frame
   (`--fixture`) and look at Tashkent city / Tashkent region / Jizzax / Sirdaryo and the Fergana valley.
3. **The towns of the other countries are quiet:** 9.5 pt, normal weight, grey ink, no frame, a half-transparent
   white box, a small grey dot. They help to find the place; they do not compete with the regions.
4. **The value is in the label:** `Navoiy +1°`, `Navoiy 4.2` (mm), `Navoiy 5 m/s`. The same colours in the legend as on the map.
5. **Wind** is drawn exactly like the temperature: the colour is the speed at 10 m in classes
   (0, 2, 4, 6, 8, 10, 12, 15, 18, 22, 26 m/s), the arrows (every ~1.2°) show where the wind blows to, the labels give
   the speed of each region, the legend says «arrows: where it blows to». Data: `U`, `V` of `wx.npz` (ECMWF, 10 m).
6. The three videos (precipitation, temperature, wind) go to the channel as one album at 08:30; the Russian and
   English albums are behind the buttons.
