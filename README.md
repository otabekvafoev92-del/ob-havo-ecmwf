# Osmon · ob-havo-ecmwf

22.12.2026: a fresh start. The old models and video builds are removed (the full code of 05–22.12.2026 is kept in the backup
`osmon-code-backup-2026-12-22.bundle`: `git clone osmon-code-backup-2026-12-22.bundle osmon`).

What is here:
- `assets/brand/` — the Osmon mark «Halqa», the seal and the corner badge (v2: `assets/brand/v2/`).
- `telegram/worker.js` — the bot @ObHavo_ECMWF_bot, paused: no buttons, one note («Osmon обновляется — скоро вернёмся»).
- `.github/workflows/bot.yml` — deploys the bot to Cloudflare on a change of `telegram/worker.js`.
- `.github/workflows/cleanup-branches.yml` — Actions → «Delete branches (manual)» → `ALL` removes every branch except main (the old videos).

New models and videos are built here task by task.
