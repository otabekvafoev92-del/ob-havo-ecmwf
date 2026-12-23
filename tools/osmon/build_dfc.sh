#!/usr/bin/env bash
# «Погода по районам»: one ECMWF IFS run (0.1°; 0.25° only as the marked reserve) → the forecasts of every place → branch «dfc» (one commit, replaced each time).
# Skips when branch dfc already holds the newest complete run, unless FORCE=yes.
set -euo pipefail
REPO="$1"; TOKEN="$2"; FORCE="${3:-no}"
python3 - <<'PY'
import json
D = json.load(open('tools/geo/osmon_directory.json'))
json.dump({'points': [dict(id=p['id'], ru=p['ru'], uz=p['uz'], centre_ru=p['centre_ru'], centre_uz=p['centre_uz'], region=p['region'], kind=p['kind'], lat=p['lat'], lon=p['lon'], elev=p['elev']) for p in D['places']]},
          open('/tmp/points.json', 'w'), ensure_ascii=False)
print('places', len(D['places']))
PY
cur=$(curl -sf "https://raw.githubusercontent.com/$REPO/dfc/index.json" | python3 -c "import json,sys;print(json.load(sys.stdin)['meta']['run'])" 2>/dev/null || echo none)
new=$(cd tools/osmon && python3 -c "import datetime as dt, data; r, res = data.choose(dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)); print(f'{r:%Y-%m-%dT%H:%MZ}')" | tail -1)
echo "dfc holds: $cur · newest complete run: $new"
if [ "$cur" = "$new" ] && [ "$FORCE" != "yes" ]; then echo "already built — nothing to do"; exit 0; fi
python3 -u tools/osmon/data.py /tmp/dfc_data --points /tmp/points.json --no-probe
python3 -u tools/osmon/products.py /tmp/dfc_data/ifs_points.json tools/geo/osmon_directory.json /tmp/dfc --workers 4
cd /tmp/dfc && git init -q && git checkout -q -b dfc && git add -A
git -c user.name=bot -c user.email=bot@users.noreply.github.com commit -qm "districts $(date -u +%F' '%H:%M) run $new"
git push -fq "https://x-access-token:$TOKEN@github.com/$REPO" dfc
echo "pushed dfc: run $new"
