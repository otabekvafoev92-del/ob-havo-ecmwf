# Osmon · ob-havo-ecmwf

22.12.2026: a fresh start. The old models and video builds are removed (the full code of 05–22.12.2026 is kept in the backup
`osmon-code-backup-2026-12-22.bundle`: `git clone osmon-code-backup-2026-12-22.bundle osmon`).

What is here:
- `assets/brand/` — the Osmon mark «Halqa», the seal and the corner badge (v2: `assets/brand/v2/`).
- `telegram/worker.js` — the bot @ObHavo_ECMWF_bot. Menu: 🇺🇿 Uzbekistan / 🌍 the whole world / 🌍 Europe | 🌏 Asia → 🌡 Temperature | 🌧 Precipitation and clouds / 💨 Wind | 📅 Weekly maps → 🎬 72 h / 7 d | 14 d; uz, ru, en.
  Where the bot takes each forecast (a generator only has to write its file under this name):
  - video: branch `video`, `<uz|world|europe|asia>/<temp|precip|wind>_<72h|7d|14d>_<uz|ru|en>.mp4`
  - weekly map (the calendar week Monday–Sunday): branch `week`, `<territory>/<temp|precip>_<monday YYYY-MM-DD>_<lang>.png`
  - today in the regions: branch `short`, `short_<uz|ru>.mp4` (`tools/short`, `short.yml`)
  A file that is not built yet → «this forecast is not ready yet» in the user's language.
- `.github/workflows/bot.yml` — tests every menu combination (`telegram/tests`) and deploys the bot to Cloudflare.
- `.github/workflows/cleanup-branches.yml` — Actions → «Delete branches (manual)» → `ALL` removes every branch except main (the old videos).

New models and videos are built here task by task.
