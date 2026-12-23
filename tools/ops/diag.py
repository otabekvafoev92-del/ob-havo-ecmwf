"""Osmon · read-only diagnostics of the production bot + a backup of its database (owner's request, 23.12.2026).

The repository is public, so this prints ONLY aggregates: counts, dates, names of tables / scripts / bindings / commands.
Never a token, a secret value, a user's name, username or Telegram ID, never a message text.

  python diag.py diag            — read-only: D1 (schema, counts, history), the worker (version, bindings, schedules, other scripts),
                                   Workers analytics (requests, errors, cron runs), Telegram (webhook, commands) if a bot token secret exists
  python diag.py backup          — D1 export (SQL dump) → a NEW private D1 database in the same Cloudflare account (osmon-backup-YYYY-MM-DD),
                                   then the row counts of every table compared; the Time Travel bookmark of «now» is printed for point-in-time restore.
                                   Nothing in the production database is changed or deleted.
"""
import datetime as dt, hashlib, json, os, sys, time, urllib.parse
import requests

A = 'ed0f287fbf7471f481c3b797c091d6bc'; D = '19e0f252-1086-4e37-9722-e63a9ccf730d'; SCRIPT = 'osmon-bot'; CHAN = -1005868797289
CF = 'https://api.cloudflare.com/client/v4'
H = {'Authorization': 'Bearer ' + os.environ.get('CF', '')}
TT = os.environ.get('TT', '')


def cf(method, path, **kw):
    r = requests.request(method, CF + path, headers={**H, **kw.pop('headers', {})}, timeout=120, **kw)
    try: j = r.json()
    except Exception: return {'success': False, 'errors': [f'HTTP {r.status_code}']}
    return j


def errs(j): return '; '.join(str(e.get('message', e)) if isinstance(e, dict) else str(e) for e in (j.get('errors') or []))[:300]


def sql(q, db=D):
    j = cf('POST', f'/accounts/{A}/d1/database/{db}/query', json={'sql': q})
    if not j.get('success'): return None, errs(j)
    return (j['result'] or [{}])[0].get('results', []), None


def one(q, db=D):
    r, e = sql(q, db); return (list(r[0].values())[0] if r else None) if not e else f'ошибка: {e}'


def section(t): print(f'\n===== {t} =====', flush=True)


def d1_report(db=D, label='production'):
    section(f'D1 {label}: tables and row counts')
    tabs, e = sql("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%' ORDER BY name", db)
    if e: print('D1 not readable:', e); return {}
    counts = {}
    for t in [x['name'] for x in tabs]:
        counts[t] = one(f'SELECT COUNT(*) FROM "{t}"', db)
        cols, _ = sql(f'PRAGMA table_info("{t}")', db)
        print(f'  {t:14s} {str(counts[t]):>8s} rows · columns: {", ".join(c["name"] for c in (cols or []))[:220]}')
    return counts


def diag():
    now = dt.datetime.now(dt.timezone.utc)
    print('checked', now.strftime('%Y-%m-%d %H:%M UTC'))
    c = d1_report()
    section('D1: users and history (aggregates only)')
    Q = {
        'users total': 'SELECT COUNT(*) FROM users',
        'users with lang uz / ru / other': "SELECT SUM(lang='uz') || ' / ' || SUM(lang='ru') || ' / ' || SUM(lang IS NULL OR lang NOT IN ('uz','ru')) FROM users",
        'osmon_lang uz / ru / other': "SELECT SUM(lang='uz') || ' / ' || SUM(lang='ru') || ' / ' || SUM(lang NOT IN ('uz','ru')) FROM osmon_lang",
        'seen in 7 / 30 / 90 days': "SELECT SUM(seen > datetime('now','-7 day')) || ' / ' || SUM(seen > datetime('now','-30 day')) || ' / ' || SUM(seen > datetime('now','-90 day')) FROM users",
        'first seen known / missing': "SELECT SUM(first IS NOT NULL) || ' / ' || SUM(first IS NULL) FROM users",
        'first seen: earliest / latest': "SELECT MIN(first) || ' / ' || MAX(first) FROM users",
        'last seen: latest': 'SELECT MAX(seen) FROM users',
        'channel check: sub_ok 1 / 0 / never': "SELECT SUM(sub_ok=1) || ' / ' || SUM(sub_ok=0) || ' / ' || SUM(sub_ok IS NULL) FROM users",
        'group / channel subscriptions (subs)': "SELECT COUNT(*) || ' (private ' || SUM(type='private') || ')' FROM subs",
        'notif sections saved': 'SELECT COUNT(*) FROM notif',
        'daily: days / first / last': "SELECT COUNT(DISTINCT day) || ' / ' || MIN(day) || ' / ' || MAX(day) FROM daily",
        'uses: days / last': "SELECT COUNT(DISTINCT day) || ' / ' || MAX(day) FROM uses",
        'searches: days / last': "SELECT COUNT(DISTINCT day) || ' / ' || MAX(day) FROM searches",
        'dstat: days / last': "SELECT COUNT(*) || ' / ' || MAX(day) FROM dstat",
        'meta: admin set': "SELECT CASE WHEN COUNT(*) > 0 THEN 'yes' ELSE 'no' END FROM meta WHERE k = 'admin'",
        'meta keys total': 'SELECT COUNT(*) FROM meta',
    }
    for k, q in Q.items(): print(f'  {k:38s} {one(q)}')
    r, e = sql("SELECT substr(k, 1, instr(k || '_', '_') - 1) AS p, COUNT(*) AS n FROM meta GROUP BY p ORDER BY n DESC LIMIT 15")
    print('  meta key groups:', ', '.join(f"{x['p']}:{x['n']}" for x in (r or [])) or e)
    r, e = sql("SELECT k, v FROM meta WHERE k LIKE 'fog_post_%' OR k LIKE 'mtn_post_%' OR k LIKE 'short_post_w_%' OR k LIKE 'week_post_%' OR k LIKE 'disp_%' ORDER BY k DESC LIMIT 25")
    section('channel posts and build starts recorded by the bot (latest)')
    for x in r or []: print(f"  {x['k']:34s} {x['v'][:20]}")
    section('the worker')
    s = cf('GET', f'/accounts/{A}/workers/scripts')
    for w in (s.get('result') or []): print(f"  script {w.get('id')} · modified {str(w.get('modified_on'))[:16]} · handlers {w.get('handlers')}")
    if not s.get('success'): print('  scripts list:', errs(s))
    for path, name in [(f'/accounts/{A}/workers/scripts/{SCRIPT}/schedules', 'schedules'), (f'/accounts/{A}/workers/scripts/{SCRIPT}/deployments', 'deployments'),
                       (f'/accounts/{A}/workers/scripts/{SCRIPT}/settings', 'settings'), (f'/accounts/{A}/workers/scripts/{SCRIPT}/secrets', 'secrets')]:
        j = cf('GET', path)
        if not j.get('success'): print(f'  {name}: {errs(j)}'); continue
        R = j['result']
        if name == 'schedules': print('  cron:', [x.get('cron') for x in R.get('schedules', [])])
        elif name == 'deployments': print('  deployments:', [(d.get('id', '')[:8], str(d.get('created_on'))[:16], [v.get('version_id', '')[:8] for v in d.get('versions', [])]) for d in R.get('deployments', [])[:3]])
        elif name == 'settings': print('  bindings:', [(b.get('type'), b.get('name')) for b in R.get('bindings', [])], '· compatibility', R.get('compatibility_date'))
        else: print('  secret names:', [x.get('name') for x in R])
    for sc in [w.get('id') for w in (s.get('result') or []) if w.get('id') != SCRIPT]:
        j = cf('GET', f'/accounts/{A}/workers/scripts/{sc}/schedules'); print(f'  other script {sc}: cron {[x.get("cron") for x in (j.get("result") or {}).get("schedules", [])]}')
    section('Workers analytics (last 7 days)')
    since = (now - dt.timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%SZ'); until = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    q = {'query': '''query($a:String!,$s:Time!,$u:Time!){viewer{accounts(filter:{accountTag:$a}){workersInvocationsAdaptive(limit:200,filter:{scriptName:"osmon-bot",datetime_geq:$s,datetime_leq:$u},orderBy:[date_ASC]){sum{requests errors subrequests} dimensions{date status}}}}}''',
         'variables': {'a': A, 's': since, 'u': until}}
    g = requests.post(CF + '/graphql', headers=H, json=q, timeout=60).json()
    rows = (((g.get('data') or {}).get('viewer') or {}).get('accounts') or [{}])[0].get('workersInvocationsAdaptive') if g.get('data') else None
    if rows is None: print('  analytics:', str(g.get('errors'))[:300])
    else:
        by = {}
        for x in rows: d = x['dimensions']['date']; by.setdefault(d, {}); by[d][x['dimensions']['status']] = by[d].get(x['dimensions']['status'], 0) + x['sum']['requests']
        for d in sorted(by): print(f'  {d}: ' + ', '.join(f'{k} {v}' for k, v in sorted(by[d].items())))
    section('Workers analytics: the last 3 hours by 15 minutes (requests by status, errors)')
    q2 = {'query': '''query($a:String!,$s:Time!,$u:Time!){viewer{accounts(filter:{accountTag:$a}){workersInvocationsAdaptive(limit:500,filter:{scriptName:"osmon-bot",datetime_geq:$s,datetime_leq:$u},orderBy:[datetimeFifteenMinutes_ASC]){sum{requests errors} dimensions{datetimeFifteenMinutes status}}}}}''',
          'variables': {'a': A, 's': (now - dt.timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M:%SZ'), 'u': until}}
    g2 = requests.post(CF + '/graphql', headers=H, json=q2, timeout=60).json()
    rows2 = (((g2.get('data') or {}).get('viewer') or {}).get('accounts') or [{}])[0].get('workersInvocationsAdaptive') if g2.get('data') else None
    if rows2 is None: print('  analytics:', str(g2.get('errors'))[:300])
    else:
        by = {}
        for x in rows2: d = x['dimensions']['datetimeFifteenMinutes'][11:16]; by.setdefault(d, []).append(f"{x['dimensions']['status']} {x['sum']['requests']}" + (f" (errors {x['sum']['errors']})" if x['sum']['errors'] else ''))
        for d in sorted(by): print(f'  {d} UTC: ' + ', '.join(by[d]))
    section('Telegram')
    if not TT: print('  no bot token secret in GitHub (TELEGRAM_BOT_TOKEN): the webhook and the command lists are checked by the bot itself after the update'); return
    tg = lambda m, **b: requests.post(f'https://api.telegram.org/bot{TT}/{m}', json=b, timeout=30).json()
    me = tg('getMe'); print('  bot:', (me.get('result') or {}).get('username'))
    w = tg('getWebhookInfo').get('result') or {}
    host = urllib.parse.urlparse(w.get('url', '')).netloc
    print(f"  webhook host: {host.split('.')[0][:3] + '…' + '.'.join(host.split('.')[-2:]) if host else 'NOT SET'} · pending {w.get('pending_update_count')} · secret token: {'unknown (Telegram does not report it)'}")
    print(f"  last error: {w.get('last_error_message')} at {dt.datetime.fromtimestamp(w['last_error_date'], dt.timezone.utc):%Y-%m-%d %H:%M UTC}" if w.get('last_error_date') else '  last error: none')
    print('  allowed updates:', w.get('allowed_updates') or 'default (all except chat_member)', '· max connections', w.get('max_connections'))
    u = tg('getUpdates', limit=1, timeout=0)
    print('  getUpdates by another instance:', 'refused (409: the webhook is active, a polling copy cannot receive updates)' if u.get('error_code') == 409 else f"answer {u.get('ok')} {u.get('description')}")
    for scope in ['default', 'all_private_chats', 'all_group_chats', 'all_chat_administrators']:
        for lc in ['', 'ru', 'uz', 'en']:
            r = tg('getMyCommands', scope={'type': scope}, **({'language_code': lc} if lc else {}))
            cm = [c['command'] for c in r.get('result', [])]
            if cm: print(f'  commands {scope}/{lc or "-"}: {cm}')
    mc = tg('getChatMemberCount', chat_id=CHAN); print('  channel members:', mc.get('result'))
    mb = tg('getChatMenuButton'); print('  menu button:', (mb.get('result') or {}).get('type'))


def backup():
    day = dt.date.today().isoformat(); name = f'osmon-backup-{day}'
    section('Time Travel bookmark (point-in-time restore, kept by Cloudflare for 30 days)')
    j = cf('GET', f'/accounts/{A}/d1/database/{D}/time_travel/bookmark'); bm = (j.get('result') or {}).get('bookmark')
    print('  bookmark:', bm or errs(j))
    section('export')
    j = cf('POST', f'/accounts/{A}/d1/database/{D}/export', json={'output_format': 'polling'}); url = None
    for _ in range(60):
        if not j.get('success'): print('  export:', errs(j)); return 1
        R = j['result']; st = R.get('status')
        if st == 'complete': url = R['result']['signed_url']; break
        if st == 'error': print('  export error:', R.get('error')); return 1
        time.sleep(3); j = cf('POST', f'/accounts/{A}/d1/database/{D}/export', json={'output_format': 'polling', 'current_bookmark': R.get('at_bookmark')})
    if not url: print('  export did not finish'); return 1
    dump = requests.get(url, timeout=300).content; print(f'  dump: {len(dump) / 1e6:.2f} MB, sha256 {hashlib.sha256(dump).hexdigest()[:16]}… (kept only in Cloudflare)')
    section(f'restore test: a new private database {name}')
    ex = cf('GET', f'/accounts/{A}/d1/database', params={'name': name}); nb = next((x for x in (ex.get('result') or []) if x.get('name') == name), None)
    if nb: print('  exists already — reused (re-filled from this dump)'); bid = nb['uuid']
    else:
        c = cf('POST', f'/accounts/{A}/d1/database', json={'name': name})
        if not c.get('success'): print('  create:', errs(c)); return 1
        bid = c['result']['uuid']; print('  created')
    if nb:   # an earlier attempt today: empty it first (the backup copy only — never the production database)
        tabs, _ = sql("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%'", bid)
        for t in tabs or []: sql(f'DROP TABLE IF EXISTS "{t["name"]}"', bid)
    md5 = hashlib.md5(dump).hexdigest()
    i = cf('POST', f'/accounts/{A}/d1/database/{bid}/import', json={'action': 'init', 'etag': md5})
    if not i.get('success'): print('  import init:', errs(i)); return 1
    up = requests.put(i['result']['upload_url'], data=dump, timeout=300)
    if not up.ok: print('  upload:', up.status_code); return 1
    i = cf('POST', f'/accounts/{A}/d1/database/{bid}/import', json={'action': 'ingest', 'etag': md5, 'filename': i['result']['filename']})
    for _ in range(100):
        if not i.get('success'): print('  ingest:', errs(i)); return 1
        R = i['result']
        if R.get('status') == 'complete' or (R.get('success') and R.get('result')): break
        if R.get('status') == 'error': print('  ingest error:', R.get('error')); return 1
        time.sleep(3); i = cf('POST', f'/accounts/{A}/d1/database/{bid}/import', json={'action': 'poll', 'current_bookmark': R.get('at_bookmark')})
    section('verification: every table, production vs backup')
    a = d1_report(D, 'production'); b = d1_report(bid, 'backup')
    bad = [t for t in a if str(a[t]) != str(b.get(t))]
    print('\nRESULT:', 'backup verified ✓ — all tables and row counts match' if not bad else f'MISMATCH in {bad}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(diag() or 0 if sys.argv[1] == 'diag' else backup())
