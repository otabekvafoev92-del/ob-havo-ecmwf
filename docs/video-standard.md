# Osmon video standard (prompt for every new or reworked video)

Version 21.12.2026. The owner's references:
- the 15-day films «Yog‘ingarchilik ehtimoli va harorat»;
- the fog film «Tuman · 24 soat».

Every video, old or new, is brought to this standard. Use this text as the prompt for any new video.

## Prompt

> Make an Osmon weather film from ECMWF data. 1920×1080 (horizontal) and 1080×1920 (vertical). Every forecast step is 3 hours: each step stands for ~70 % of its time, then glides smoothly to the next.
>
> **Header.** Navy (#14233a), low: 62–68 px horizontal, ~108 px vertical.
> - Left: the Osmon mark «Halqa» (ring from dawn to night with the sun), the white word «osmon», then the title «Layer · period · step · area».
> - Right: the full weekday and date in peach (#ffd29c), e.g. «Вторник, 22 декабря · 11:00». Under it, grey, the time zone and «+N h».
> - A thin orange line under the header.
>
> **Map.** Fills all the room left. Light land (#f3f0e8), blue sea, the country border dark navy.
> - Coordinates: °E along the top, °N on both sides, faint dashed graticule.
> - Thunderstorms: yellow bolts where ≥ 1 mm/3 h falls, CAPE ≥ 400 J/kg and the air is above +2 °C.
> - The round seal «OSMON · OB-HAVO / ECMWF · @osmon_obhavo» in the upper-right corner of the map.
> - The regions as white pills «Name value» with a thin orange line to their point, plus a circle with the temperature in its class colour.
>
> **Legend.** Never a wide row under the map.
> - Ordinary films: a vertical white card at the map's left edge. Title, unit in an orange chip, class cells from low (bottom) to high (top), the values at the edges. Precipitation: two columns (rain, snow), drop and snowflake icons, «гроза» with a bolt.
> - The regions board: the legend sits in the right panel under the list.
> - The same colours everywhere:
>   - precipitation: P_LEV 0.1…30 mm/3 h, RAIN_L/SNOW_L;
>   - temperature: 4 °C classes;
>   - wind: W_LEV 0…26 m/s;
>   - pressure: 980…1050 hPa, red = cyclone, blue = anticyclone.
>
> **Bottom: the dynamics.** A full-width white card «Ташкент: …»:
> - bars every 3 h (precipitation mm, or pressure for the cyclones), the orange temperature line;
> - a line at each midnight; under every day the full weekday and the date (short names only where a day is under ~90 px);
> - an orange frame and a dot with «+3°» walk with the time.
> - 72 h films may use the day cells (the current day fills orange).
>
> **Regions board** (map of Uzbekistan + right panel, like the fog film):
> - Panel 22 % wide: «Регионы · layer», unit line, 14 rows (name, short bar in the class colour, value), Tashkent city highlighted; then the legend; then the source and @osmon_obhavo · @ObHavo_ECMWF_bot.
> - A short note on the map: what the numbers mean.
>
> **Sound.** Tashkent's weather as the film runs:
> - rain (three recorded levels), snow, thunder, wind;
> - temperature films: a calm pad;
> - pressure films: the wind.
>
> **Text.** ru / uz / en. Numbers with a comma in ru/uz (0,6). Weekdays and months in full. No emoji in pictures.
>
> **Quality.**
> - Nothing overlaps: labels, cards, legend and chart are checked on stills at 3 moments (start, middle, end), both orientations.
> - File < 50 MB (Telegram). H.264 yuv420p, faststart.

## Audit of the 20–21.12.2026 changes

| Area | Done | Still open |
|---|---|---|
| Radar 72 h / 7 d / 15 d (land, vert) | navy header, vertical legend, full-width Tashkent chart, coordinates, bolts, temperature circles, sound, seal | vertical 15-day wind did not finish in time: moved to its own job |
| Regions board (72 h / 7 d / 15 d) | map + panel, legend in the panel, circles, note, sound | vertical board version |
| Cyclones and anticyclones | ECMWF msl, H/L with paths, standard legend, Tashkent pressure chart | new header and legend need a rebuild check |
| 15-day «ehtimol» films (prob15) | lower header | vertical legend, vertical version, bolts already there |
| Logo / seal | variant B «Halqa» on the radar films | the other scripts (globe, tv, mtn3d, fog) still have the old mark; bot/channel avatar: assets/brand/avatar.png must be set by the owner in BotFather / the channel |
| Colour card | tools/scales.py (ru/uz/en) | add it to the bot's help |
| Bot / channel | — | where the new films go (buttons, schedule) is still the owner's choice |

## Files
- tools/radar_video.py — layouts land, vert, board; legend_vert, legend_panel, legend_world; tchart; board_setup/update; storms; add_sound.
- prob/brand.py — mark() draws assets/brand/mark.png; seal().
- assets/brand/ — mark.png, seal.png, avatar.png, avatar_word.png.
- prob/sound.py — mode 'radar'.
- tools/scales.py — the colour card.
