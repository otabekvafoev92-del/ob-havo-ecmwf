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

Where it is applied in `telegram/worker.js`: `fitCaption`, `radarCaption2` (radar · Central Asia, radar · whole world),
`fogCaption` (fog), `enKeep` + `/start en_<key>` (the English version).
