# Osmon ob-havo — the channel's post style (the «prompt» every channel post follows)

> **Since 09.12.2026 (evening) the channel speaks Uzbek.** Every post is in Uzbek only. Under it:
> the buttons **🌐 Русский** and **🌐 English** (under an album, where Telegram shows no buttons, the same two as links
> at the end of the caption). A press opens the bot, which sends that language's post **whole: its video(s) with its text**
> (`langKeep` → `post_<lang>_<key>`, `/start ru_<key>` / `/start en_<key>`, `sendLangPost`).
> Rules 2–4 below (two languages in the caption) are replaced by this; everything else still holds.
> **Albums (the radars) cannot carry buttons**, so right under the album goes ONE short message with the button panel
> (`radarBtns`): Central Asia — «🎬 15 kunlik prognoz · 3 soatlik», «📈 Meteogramma · viloyatlar · 7 kun», «🌐 Русский», «🌐 English», «🤖 Botda ochish»;
> the world — the languages and the bot. No links in the album's caption.
> No other text messages under a video: what was there (the regions, the signals) is in the caption now.

1. **One subject — one post.** The media (a video, an album of videos, a picture) with the text in its caption.
   No second album in another language, no separate text message after it. A reply under the post only when the
   text cannot fit at all (the region list with its buttons under the 08:30 radar).
2. **Two languages in the caption: Uzbek first, then Russian.** The title is written once for both (`uz · ru`).
   Each language is a short block; the blocks are separated by an empty line. No language labels
   («O‘zbekcha», «Русский»), no flags.
3. **English is not in the caption.** Under the post: the button (or, under an album, where Telegram allows
   no buttons, the link) **🌐 English** — it opens the bot, which sends the full English text of that post.
4. **The numbers once.** Lists that are the same in every language (districts, regions with their numbers) are written
   once, with the names `uz · ru`, never repeated per language.
5. **A comment, not a table.** Each block: what (🌧 precipitation, 🌡 temperature, 🌀/🔵 pressure systems, 🌫 fog),
   where, when, how much — in plain words, conclusions first, details after; the details are dropped first
   when the caption is too long (Telegram caption ≤ 1024 characters; we keep ≤ 1000).
6. **No technical noise:** no «🛰 model · updated …» lines, no run times, no build stamps.
7. **The notice** (the disclaimer) is not added under media posts with a full caption; text-only posts carry it once.
8. **Emoji as markers only** at the start of a line: 📡 🗓 🌧 🌡 🌀 🔵 🌫 📍 👁 🕓; bold for titles and for what matters
   (likely fog, the coldest region), never whole paragraphs.

9. **Under every post: two buttons** — «🤖 Botda ochish · Открыть в боте» and «🌐 English» (`chanKb`).
   Where the post's video exists in English (the story «tomorrow», the Amirsoy cameras), the English button sends that video.
10. **The links of the channel and the bot** end every post in one line: `🌐 English · 📣 @osmon_obhavo · 🛰️ @ObHavo_ECMWF_bot` (`promo` in `tg`); captions are fitted to 960 characters to leave room for it.
11. **One video, not three.** A video made in several languages goes to the channel in Uzbek only; the Russian one serves the bot's users.

The posts of the day and where they are made:
07:10 brief `chanBrief` · 07:30 air quality `chanAir`/`airChanText` (Uzhydromet ИЗА + CAMS 72 h) · 07:30 mountains `sendMountains`/`mtnCap` · 08:00 satellite `sendSat` · 08:30 radar `chanRadar` ·
10:00 Amirsoy `sendCam` · 11:00 14 regions + signals (specials `short_m`, `biCap`) · Sun 12:50 15 days `chanPost72`/`repCaptionBi` ·
15:00 world radar `chanRadarW` · 19:50 world (specials `world`) · 20:00 satellite of the day `chanSat` · 20:15 explainer (specials `expl`) ·
20:40 tomorrow `chanUstory` · fog `fogChan`.

Where it is applied in `telegram/worker.js`: `fitCaption`, `radarCaption2` (radar · Central Asia, radar · whole world),
`fogCaption` (fog), `enKeep` + `/start en_<key>` (the English version).


## How the text of a post is written (the «prompt»)

Write every caption as an editor of a weather channel would, for a reader on a phone:

1. **The conclusion first, in one line:** the most important fact of the post (where the most snow falls and when,
   where it rains most, which region is coldest). The reader who stops there already knows the main thing.
2. **Then the details, one small block per place**, always in the same order of the places (the official order of the
   regions; the resorts as in the bot). A block is one or two lines: the name `uz · ru` in bold with the height or the
   kind of place, then the numbers on their own short line.
3. **Numbers are language-neutral and written once:** `10.12 ~18`, `+7° / −3°`, `💧60%`, `⛄ 28`. Dates as dd.mm, no
   weekday words (they would need two languages). Units are explained once in the legend at the end (`sm · см`).
4. **No repeated sentences in two languages when a bilingual label does the job:** «Bugun · Сегодня»,
   «kunduz · день / tun · ночь». A full sentence in both languages only for a short summary line (the 72-hour radar line).
5. **Short words, no filler:** no «ожидается», «по данным», «обновлено», no technical names of models or runs in the text.
6. **The legend in italics at the end**, then the links line (added by `promo`).
7. **Length:** aim for 500–900 visible characters; when it does not fit, drop in this order: the percentages,
   the Russian names in the list, the Russian summary line — never the regions themselves.

### The look of each post

- **Mountains (07:30):** `🏔 Tog‘lar: qor · Горы: снег` → `❄️ Eng ko‘p qor · Больше всего снега: … — ~18 sm, 10.12` →
  per resort `⛰ Name · Название · 1700 m` / `❄️ 10.12 ~18 · 11.12 ~4   ⛄ 19` → the legend.
- **Radar · Central Asia (08:30):** title and period → `🌧` the 72 hours in one line uz and one line ru →
  `📍 Bugun · Сегодня (kunduz · день / tun · ночь)` and the 14 regions, one line each: icon, name uz · ru, day / night →
  `🎬 15 kun · 📈 7 kun · 🌐 English` as links.
- **Radar · whole world (15:00):** title and period → per language `🌧` the wettest places, `🌡` the hottest,
  then the cyclones and anticyclones one line each (`🌀` / `🔵`, where, where to, stronger or weaker, the pressure).


## On time

The channel's jobs run every 10 minutes: in the watch run (:10/:30/:50) and, first of all, in the main run (:00/:20/:40).
A post is never more than 10 minutes late when its video is ready; when the video is not ready yet, the post waits for it.
