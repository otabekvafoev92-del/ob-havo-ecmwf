# Cloud archive: Google Drive (main) + OneDrive (recovery copy)

The working data stay on GitHub (branches and Pages): the bot and Telegram read them by fast direct links.
`.github/workflows/archive.yml` copies the day's products twice a day (08:40 and 20:40 Tashkent) to both drives with rclone,
checks every file by its checksum and writes `status.json` to the branch `archive-status` for the bot's 6-hour briefing.

## Folder layout (both drives, root folder `Osmon-ob-havo`)

| Folder | Google Drive | OneDrive | Kept |
|---|---|---|---|
| `products/YYYY/MM/DD/<branch>/` (evening run) videos, pictures, JSON of the channel's products | ✔ | — | 180 days |
| `products-json/YYYY/MM/DD/` only the JSON of the products | — | ✔ | for ever |
| `raw/npz/YYYY/MM/DD/HHMM/` ECMWF fields of the newest run | ✔ | ✔ | 365 days |
| `data/YYYY/MM/DD/` and `data/latest/` decade forecasts, reanalysis | ✔ | ✔ | for ever |

## Connecting the drives (done once, on your own computer)

1. Install rclone: https://rclone.org/downloads/
2. **Google Drive** — own OAuth client (rclone's shared one is slow and rate-limited):
   - Google Cloud Console → new project → *APIs & Services* → enable **Google Drive API**.
   - *OAuth consent screen*: type **External**, add yourself as a test user, then **Publish app → In production**
     (in «Testing» the refresh token stops working after 7 days).
   - *Credentials* → *Create credentials* → **OAuth client ID** → type **Desktop app** → keep the client ID and secret.
   - `rclone config` → `n` → name **gdrive** → storage `drive` → paste the client ID and secret → scope **`drive`**
     (or `drive.file`: rclone then sees only the files it created itself) → auto config `y` → sign in with the Google account that has 1 TB.
3. **OneDrive** (personal Microsoft account):
   - `rclone config` → `n` → name **onedrive** → storage `onedrive` → leave client ID empty → region **global** →
     auto config `y` → sign in with the Microsoft account that has 1 TB → choose **OneDrive Personal**.
   - Permissions asked: `Files.ReadWrite`, `offline_access` (the refresh token; it renews itself while the job runs — at least once in 90 days).
4. Put the config into GitHub: `base64 -w0 ~/.config/rclone/rclone.conf` (on Windows: `%APPDATA%\rclone\rclone.conf`, encode in PowerShell with
   `[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:APPDATA\rclone\rclone.conf"))`) → repository → *Settings → Secrets and variables → Actions*
   → *New repository secret* → name **`RCLONE_CONF`**, value: the base64 text. The file holds the tokens: never commit it.
5. Actions → *Archive to Google Drive and OneDrive* → *Run workflow*. The next bot briefing shows the free space of both drives.

## Failure behaviour

- Each upload: 5 retries (30 s apart) + 20 low-level retries; then `rclone check --one-way` compares checksums (MD5 on Google Drive, QuickXorHash on OneDrive).
- A failed folder is listed in `status.json → failed` with the tail of the rclone log; the bot warns at once and repeats it in the briefing.
- The archive job never touches the forecast builds: a drive outage only delays the copy (the next run copies the missing files, `rclone copy` skips the present ones).
- Nothing on GitHub is deleted by this job; old cloud copies are pruned only by age (`--min-age`).
