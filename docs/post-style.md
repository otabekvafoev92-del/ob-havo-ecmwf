# Osmon ob-havo — the channel's post style (the «prompt» every channel post follows)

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
07:10 brief `chanBrief` · 07:30 mountains `sendMountains`/`mtnCap` · 08:00 satellite `sendSat` · 08:30 radar `chanRadar` ·
10:00 Amirsoy `sendCam` · 11:00 14 regions + signals (specials `short_m`, `biCap`) · Sun 12:50 15 days `chanPost72`/`repCaptionBi` ·
15:00 world radar `chanRadarW` · 19:50 world (specials `world`) · 20:00 satellite of the day `chanSat` · 20:15 explainer (specials `expl`) ·
20:40 tomorrow `chanUstory` · fog `fogChan`.

Where it is applied in `telegram/worker.js`: `fitCaption`, `radarCaption2` (radar · Central Asia, radar · whole world),
`fogCaption` (fog), `enKeep` + `/start en_<key>` (the English version).
