#!/usr/bin/env bash
# The database backup outside the bot (the owner, 25.12.2026): the bot's own copy was cut off by Cloudflare's limits (178 MB, old pictures).
# Official export (wrangler d1 export --remote) → restored into a temporary SQLite database → integrity check and row counts per table
# against the live database → gzip parts up to 49 MB → the owner in Telegram, then a summary. Nothing of the data goes to the logs.
# env: D1TOK (D1 token), TGT (bot token), A (account), D (database id). Needs node, sqlite3, curl, python3.
set -euo pipefail
U="https://api.cloudflare.com/client/v4/accounts/$A/d1/database/$D"
q() { python3 -c "import json,sys;print(json.dumps({'sql':sys.argv[1]}))" "$1" | curl -sS -X POST "$U/query" -H "Authorization: Bearer $D1TOK" -H "Content-Type: application/json" --data @-; }
counts() { q "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%'" | python3 -c "import json,sys;print(' '.join(x['name'] for x in json.load(sys.stdin)['result'][0]['results']))" > /tmp/tabs
  for t in $(cat /tmp/tabs); do printf '%s %s\n' "$t" "$(q "SELECT COUNT(*) AS n FROM \"$t\"" | python3 -c "import json,sys;print(json.load(sys.stdin)['result'][0]['results'][0]['n'])")"; done; }
CHAT=$(q "SELECT v FROM meta WHERE k='admin'" | python3 -c "import json,sys;r=json.load(sys.stdin)['result'][0]['results'];print(r[0]['v'] if r else '')")
[ -n "$CHAT" ] || { echo "::error::no owner chat in the database"; exit 1; }
echo "::add-mask::$CHAT"
tg() { curl -sS "https://api.telegram.org/bot$TGT/sendMessage" --form-string "chat_id=$CHAT" --form-string "parse_mode=HTML" --form-string "text=$1" > /dev/null; }
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
counts > "$W/before"
T0=$(date +%s)
( cd telegram && CLOUDFLARE_API_TOKEN="$D1TOK" CLOUDFLARE_ACCOUNT_ID="$A" npx -y wrangler@4 d1 export osmon --remote --output "$W/db.sql" > "$W/wr.log" 2>&1 ) || { tail -5 "$W/wr.log" | sed 's/^/wrangler: /'; tg "⚠️ <b>Резервная копия базы</b>: выгрузка Cloudflare не удалась ($(date -u +%H:%M) UTC). Повтор — следующей ночью или кнопкой."; exit 1; }
T1=$(date +%s); counts > "$W/after"
sqlite3 "$W/r.db" < "$W/db.sql"
IC=$(sqlite3 "$W/r.db" "PRAGMA integrity_check;")
python3 - "$W" "$IC" <<'PY' > "$W/report"
import sqlite3, sys
W, ic = sys.argv[1], sys.argv[2]
rd = lambda f: dict(l.split() for l in open(f'{W}/{f}') if l.strip())
b, a = rd('before'), rd('after'); c = sqlite3.connect(f'{W}/r.db'); ok = ic == 'ok'; rows = []
for t in sorted(b):
    n = c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]; lo, hi = sorted((int(b[t]), int(a.get(t, b[t]))))
    good = lo <= n <= hi; ok &= good; rows.append(f"{'✓' if good else '✗'} {t}: {n}" + ('' if good else f' (в базе {lo}–{hi})'))
print('OK' if ok else 'BAD'); print('\n'.join(rows))
PY
STATUS=$(head -1 "$W/report"); echo "restore check: $STATUS · integrity $IC · export $((T1 - T0)) s"
gzip -9 -c "$W/db.sql" > "$W/osmon.sql.gz"; SZ=$(stat -c %s "$W/osmon.sql.gz")
split -b 49M -d -a 2 "$W/osmon.sql.gz" "$W/part_"; N=$(ls "$W"/part_* | wc -l); i=0; sent=0; STAMP=$(TZ=Asia/Tashkent date +%Y-%m-%d_%H-%M)
for f in "$W"/part_*; do i=$((i + 1)); name="osmon_db_${STAMP}.sql.gz"; [ "$N" -gt 1 ] && name="osmon_db_${STAMP}.sql.gz.part$i"
  r=$(curl -sS "https://api.telegram.org/bot$TGT/sendDocument" --form-string "chat_id=$CHAT" --form-string "caption=💾 Часть $i из $N · $(( $(stat -c %s "$f") / 1000000 )) МБ" -F "document=@$f;filename=$name")
  echo "$r" | grep -q '"ok":true' && sent=$((sent + 1)) || echo "::warning::part $i was not accepted: $(echo "$r" | head -c 160)"
done
JOIN=$([ "$N" -gt 1 ] && echo $'\n<i>Части склеиваются: cat osmon_db_*.part* &gt; osmon_db.sql.gz</i>' || true)
tg "💾 <b>Резервная копия базы osmon</b> · $(TZ=Asia/Tashkent date '+%d.%m.%Y %H:%M') (Ташкент)
Способ: официальная выгрузка Cloudflare D1 (SQL) · $((T1 - T0)) с
Файлов: $sent из $N · $((SZ / 1000000)) МБ (сжато)
Проверка восстановления: $([ "$STATUS" = OK ] && echo '✓ копия развёрнута во временную базу, целостность ok, все строки на месте' || echo "✗ расхождение (целостность: $IC)")$JOIN

$(tail -n +2 "$W/report")"
[ "$STATUS" = OK ] && [ "$sent" = "$N" ]
