# Task (prompt): the audit of what nobody uses

**Goal.** Find the reports, videos and bot sections that nobody opens, and stop spending GitHub Actions minutes,
Cloudflare requests and Telegram traffic on them. Nothing is switched off without the owner's «yes».

## The data (collected since 10.12.2026)

- `uses` (D1): every button press, command and deep link, as a short key per day — `cb:<prefix>`, `cmd:/start p15`,
  `cmd:/start ru_*`, `kb:<keyboard button>`. Counts only; free text (city names) is never kept.
- `notif`: the subscriptions by section (`days`, `brief`, `hourly`, `air`, `fog`, `dyn`, `mtn`, `cam`).
- `mtn`, `watch`, `pvq` (place videos), `searches`, `hits` (the site), `dstat`.
- All of it is in `GET /usage` of the worker (counts only). `usage-peek.yml` saves it to the branch `usage-peek`.
- The cost: the minutes of each workflow over the same period (`actions/runs`, `run_started_at` → `updated_at`).

## What to do (after 14 days of data, not earlier)

1. Map every key of `uses` to a product (the callback prefixes and the deep links in `telegram/worker.js`), and every
   product to the workflow and the branch that builds it (`HEALTH`, `STARTS`, `.github/workflows/*.yml`).
2. For every product give one line: **uses in 14 days · subscribers · Actions minutes in 14 days · minutes per use**.
3. Put each product in one group:
   - **nobody** — 0 uses and 0 subscribers in 14 days → propose to switch off the build (keep the code);
   - **rare** — 1–5 uses → propose to build it on demand only (when pressed) or less often;
   - **expensive** — more than 30 Actions minutes per use → propose a cheaper schedule or a smaller output;
   - **keep** — everything else.
   The channel posts count as used (the channel is the audience): judge them by the post views, not by `uses`.
4. Write the result as a short table for the owner (in Russian), most expensive unused first, with the saving in
   minutes a month for each proposal. No changes yet.
5. Only after the owner's «yes» for a line: switch that build off (its cron / its `STARTS` entry / its menu button),
   write what was done in this file under «Done», and keep the code so it can be switched back.

## Known already (10.12.2026, before the counting started)

- Subscriptions: brief 68 · days 41 · hourly 22 · air 8 · mtn 6 (+11 in `mtn`) · fog 4 · dyn 2 · cam 1 (a group).
- The most expensive builds of the last 7 days: Amirsoy webcams ~2900 min (12 runs), Satellite in true colour ~1800,
  ECMWF forecast ~1240, the 15-day videos of the bot's countries ~590, decades EC46 ~490, place videos ~400 (63 runs).
- Candidates to look at first: the Amirsoy webcams (one channel post a day, one group subscribed), the 15-day videos
  of other countries (few users outside Uzbekistan: en 6, tr 2), «World mountains» (152 runs a week), the extra
  videos other than «short» (dust, frost, models, pass, sky, snow, week), «dyn» and «fog» subscriptions.

## Done

(nothing yet)
