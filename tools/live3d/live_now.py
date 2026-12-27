"""OSMON LIVE · Joriy ob-havo — operational mode: fresh observations → film in under a minute (the owner, 26.12.2026 21:43).

  python live_now.py OUT [--replay-hours H] [--state state.json] [--dem cache.npz]

1. Fetch the fresh reports: METAR/SPECI of Uzbekistan's 11 airports (aviationweather.gov) and SYNOP of Uzhydromet's stations (OGIMET).
2. Keep only fresh, confirmed fog and snow: METAR within 75 min, SYNOP within 70 min of now (--replay-hours: the latest phenomenon of
   the last H hours — a test on real past reports, said so in the caption).
3. «No data» is never «no phenomenon»: OUT/live.json says how many stations reported; with no reports at all, status = no_data.
4. Not again for the same reports: state.json keeps what was published; a new film only for a new place, a new phenomenon, stronger snow
   or a worse visibility (thresholds 1000 / 500 / 200 m).
5. The film (live3d --fast, all places in one film), the Uzbek text and narration (the voice made while the film renders).
OUT/live.json: status, events, caption, the times (observation, fetched, film ready, ready to publish).
"""
import argparse, datetime as dt, json, math, os, pathlib, re, subprocess, sys, threading, time
import requests

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}
T_START = time.time()
now_utc = lambda: dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
LOC = lambda t: t + dt.timedelta(hours=5)

AIR = {   # ICAO: uz place, region, lat, lon
    'UZTT': ('Toshkent', 'Toshkent shahri', 41.258, 69.281), 'UZFN': ('Namangan', 'Namangan viloyati', 40.984, 71.557),
    'UZFA': ('Andijon', 'Andijon viloyati', 40.727, 72.294), 'UZFF': ('Farg‘ona', 'Farg‘ona viloyati', 40.359, 71.745),
    'UZSS': ('Samarqand', 'Samarqand viloyati', 39.700, 66.984), 'UZSB': ('Buxoro', 'Buxoro viloyati', 39.775, 64.483),
    'UZSA': ('Navoiy', 'Navoiy viloyati', 40.117, 65.171), 'UZSK': ('Qarshi', 'Qashqadaryo viloyati', 38.803, 65.774),
    'UZST': ('Termiz', 'Surxondaryo viloyati', 37.287, 67.310), 'UZNU': ('Urganch', 'Xorazm viloyati', 41.584, 60.642),
    'UZNN': ('Nukus', 'Qoraqalpog‘iston Respublikasi', 42.488, 59.623)}
WX = re.compile(r'^(?:[-+]|VC)?(?:MI|BC|PR|DR|BL|SH|TS|FZ)?(?:DZ|RA|SN|SG|PL|GR|GS|BR|FG|FU|HZ|DU|SA)+$')
RANK = {'fzfg': 2, 'fog': 2, 'fogd': 3, 'snow1': 1, 'snow2': 2, 'snow3': 3, 'mix': 2}
WORD = {'fzfg': 'muzlovchi tuman', 'fog': 'tuman', 'fogd': 'quyuq tuman', 'snow1': 'kuchsiz qor', 'snow2': 'qor', 'snow3': 'kuchli qor', 'mix': 'qor aralash yomg‘ir'}
MOUNTAIN = {'38816', '38818'}   # Minchuqur, Oqrabot: high mountain stations — their fog is the cloud on the mountain
KIND = {'fzfg': 'frz_fog', 'fog': 'fog', 'fogd': 'fog', 'snow1': 'snow', 'snow2': 'snow', 'snow3': 'snow_heavy', 'mix': 'mix'}


ONES = ['nol', 'bir', 'ikki', 'uch', 'to‘rt', 'besh', 'olti', 'yetti', 'sakkiz', 'to‘qqiz']
TENS = {1: 'o‘n', 2: 'yigirma', 3: 'o‘ttiz', 4: 'qirq', 5: 'ellik'}
TENS2 = {1: 'o‘n', 2: 'yigirma', 3: 'o‘ttiz', 4: 'qirq', 5: 'ellik', 6: 'oltmish', 7: 'yetmish', 8: 'sakson', 9: 'to‘qson'}
def num_uz(n):
    if n < 10: return ONES[n]
    t, o = divmod(n, 10); return TENS[t] + ('' if o == 0 else ' ' + ONES[o])
def son_uz(n):
    """any whole number 0…99 999 in Uzbek words (the voice reads words more cleanly than digits)"""
    n = int(round(abs(n)))
    if n < 60: return num_uz(n) if n < 10 or n // 10 in TENS else num_uz(n)
    out = []
    th, n = divmod(n, 1000)
    if th: out.append(('' if th == 1 else son_uz(th) + ' ') + 'ming')
    h, n = divmod(n, 100)
    if h: out.append(('' if h == 1 else ONES[h] + ' ') + 'yuz')
    if n: t, o = divmod(n, 10); out.append((TENS2[t] if t else '') + (' ' if t and o else '') + (ONES[o] if o else ''))
    return ' '.join(x.strip() for x in out if x.strip())


def soat_uz(t):
    """22:00 → «soat yigirma ikkida», 22:30 → «soat yigirma ikki o‘ttizda» (for the voice; the screen shows digits)"""
    h, m = t.hour, t.minute
    if h == 0: return f"tungi soat o‘n ikki{'' if m == 0 else ' ' + num_uz(m)}da"
    return f"soat {num_uz(h) if m == 0 else num_uz(h) + ' ' + num_uz(m)}da"


ELEVEN_VOICE = os.environ.get('ELEVEN_VOICE_ID') or 'lfURk3CpW1Pit4p2rQoL'   # «Akmal — Calm Educator and Narrator», an Uzbek voice of the ElevenLabs library (the owner chose «спокойнее», 27.12.2026)


def eleven(texts, d):
    """the lines read by ElevenLabs (the owner's subscription; key: secret ELEVENLABS_API_KEY) → d/i.mp3; a line that fails stays missing"""
    import requests
    from concurrent.futures import ThreadPoolExecutor
    key = os.environ.get('ELEVENLABS_API_KEY', '')
    def one(it):
        i, t = it
        for k in range(3):
            try:
                r = requests.post(f'https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE}?output_format=mp3_44100_128', timeout=60,
                                  headers={'xi-api-key': key, 'Content-Type': 'application/json'},
                                  json=dict(text='[calm, measured] ' + t, model_id='eleven_v4', voice_settings=dict(stability=0.6, similarity_boost=0.8, style=0.0, speed=0.95)))
                if r.status_code == 200 and len(r.content) > 2000: (d / f'{i}.mp3').write_bytes(r.content); return True
                print('ElevenLabs', r.status_code, r.text[:160], flush=True)
                if r.status_code in (400, 401, 402, 403): return False
            except Exception as e: print('ElevenLabs', e, flush=True)
            time.sleep(2 + 2 * k)
        return False
    with ThreadPoolExecutor(3) as ex: return all(ex.map(one, enumerate(texts)))


def speak(texts, d):
    """each line read by the voice into d/i.mp3; returns the lengths (s). Uzbek Latin with the proper letters ʻ (oʻ, gʻ) and ʼ.
    OSMON_VOICE=eleven: ElevenLabs (Akmal); if any line fails there, the whole narration falls back to the Edge voice (one voice per film)."""
    import asyncio
    d.mkdir(parents=True, exist_ok=True)
    used = 'edge'
    if os.environ.get('OSMON_VOICE') == 'eleven' and os.environ.get('ELEVENLABS_API_KEY'):
        if eleven([t.replace('‘', 'ʻ').replace('’', 'ʼ') for t in texts], d): used = 'eleven'
        else:
            for f in d.glob('*.mp3'): f.unlink()
            print('ElevenLabs failed: the Edge voice reads this film', flush=True)
    async def one(i, t):
        import edge_tts
        t = t.replace('‘', 'ʻ').replace('’', 'ʼ')
        for k in range(3):
            try:
                await edge_tts.Communicate(t, 'uz-UZ-SardorNeural', rate='-6%', pitch='-2Hz').save(str(d / f'{i}.mp3')); return
            except Exception: await asyncio.sleep(1 + k)
    async def all_():
        await asyncio.gather(*[one(i, t) for i, t in enumerate(texts)])
    if used == 'edge':
        try: asyncio.run(all_())
        except Exception: return None
    print('voice:', used, flush=True)
    out = []
    for i in range(len(texts)):
        p = d / f'{i}.mp3'
        if not p.exists(): out.append(None); continue
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)], capture_output=True, text=True)
        out.append(float(r.stdout.strip() or 0) or None)
    return out


def metar_cls(toks, vis):
    out = []
    for t in toks:
        if t.startswith(('VC', 'RE')): continue
        b = t.lstrip('+-')
        if 'SN' in b and ('RA' in b or 'DZ' in b): out.append('mix')
        elif ('SN' in b or 'SG' in b) and not b.startswith(('DR', 'BL')): out.append('snow3' if t.startswith('+') else 'snow1' if t.startswith('-') else 'snow2')
        if 'FG' in b and not b.startswith(('MI', 'BC', 'PR')): out.append(('fzfg' if b.startswith('FZ') else 'fogd' if vis is not None and vis < 200 else 'fog'))
    return out


def synop_cls(ww, vis):
    if ww is None: return []
    w = int(ww); out = []
    if 41 <= w <= 49: out.append('fogd' if vis is not None and vis < 200 else 'fog')
    if w in (70, 71, 85): out.append('snow1')
    elif w in (72, 73): out.append('snow2')
    elif w in (74, 75, 86): out.append('snow3')
    elif w in (68, 69, 83, 84): out.append('mix')
    return out


def metars(hours):
    r = requests.get('https://aviationweather.gov/api/data/metar', params=dict(ids=','.join(AIR), hours=int(math.ceil(hours)), format='raw'), headers=UA, timeout=30)
    r.raise_for_status(); utc = now_utc(); out = []
    for l in r.text.splitlines():
        g = l.split()
        if len(g) < 4: continue
        i = 1 if g[0] in ('METAR', 'SPECI') else 0; icao = g[i]
        m = re.fullmatch(r'(\d\d)(\d\d)(\d\d)Z', g[i + 1]) if icao in AIR else None
        if not m: continue
        t = utc.replace(day=int(m[1]), hour=int(m[2]), minute=int(m[3]), second=0, microsecond=0)
        if t > utc + dt.timedelta(minutes=5): continue
        body = g[i + 2:]; body = body[:body.index('RMK')] if 'RMK' in body else body
        body = body[:next((k for k, x in enumerate(body) if x in ('TEMPO', 'BECMG', 'NOSIG')), len(body))]   # the observation, not the trend
        vis = 10000 if 'CAVOK' in body else next((int(x) for x in body if re.fullmatch(r'\d{4}', x)), None)
        toks = [x for x in body if WX.match(x)]
        tm = next((re.fullmatch(r'(M?\d\d)/(M?\d\d)?', x) for x in body if re.fullmatch(r'M?\d\d/(M?\d\d)?', x)), None)
        temp = (-int(tm[1][1:]) if tm[1].startswith('M') else int(tm[1])) if tm else None
        cov = [x[:3] for x in body if re.fullmatch(r'(FEW|SCT|BKN|OVC)\d{3}(CB|TCU)?', x)] + (['VV'] if any(x.startswith('VV') for x in body) else [])
        n8 = 0 if any(x in body for x in ('CAVOK', 'NSC', 'SKC', 'CLR', 'NCD')) else max([{'FEW': 2, 'SCT': 4, 'BKN': 6, 'OVC': 8, 'VV': 8}[c] for c in cov], default=None)
        p = AIR[icao]
        out.append(dict(n8=n8, mist=any(t.lstrip('+-') in ('BR', 'HZ') for t in toks), id=icao, src='METAR' if g[0] != 'SPECI' else 'SPECI', src_uz=f'{p[0]} aeroporti ({g[0] if g[0] in ("METAR", "SPECI") else "METAR"})',
                        place=p[0], region=p[1], lat=p[2], lon=p[3], time=t, vis=vis, temp=temp, cls=metar_cls(toks, vis), raw=l.strip()))
    return out


def synops(hours):
    S = json.load(open(HERE / 'stations_uz.json'))
    B = now_utc() - dt.timedelta(hours=hours); E = now_utc(); out = []
    r = requests.get('https://www.ogimet.com/cgi-bin/getsynop', params=dict(block='38', begin=B.strftime('%Y%m%d%H%M'), end=E.strftime('%Y%m%d%H%M')), headers=UA, timeout=30)
    r.raise_for_status()
    for l in r.text.splitlines():
        p = l.split(',')
        if len(p) < 7 or p[0] not in S: continue
        g = ','.join(p[6:]).split()
        try: i = g.index(p[0])
        except ValueError: continue
        ir = g[i + 1] if len(g) > i + 1 else ''
        vv = int(ir[3:5]) if len(ir) == 5 and ir[3:5].isdigit() else None
        vis = None if vv is None else vv * 100 if vv <= 50 else (vv - 50) * 1000 if 56 <= vv <= 80 else (vv - 74) * 5000 if 81 <= vv <= 88 else {90: 25, 91: 50, 92: 200, 93: 500, 94: 1000, 95: 2000, 96: 4000, 97: 10000, 98: 20000, 99: 50000}.get(vv)
        end = g.index('333') if '333' in g else len(g)
        ww = next((x[1:3] for x in g[i + 3:end] if re.fullmatch(r'7\d{4}', x)), None)
        tg = next((x for x in g[i + 3:end] if re.fullmatch(r'1[01]\d{3}', x)), None); temp = (-1 if tg[1] == '1' else 1) * int(tg[2:]) / 10 if tg else None
        s = S[p[0]]
        out.append(dict(id=p[0], src='SYNOP', src_uz=f'{s["uz"]} meteostansiyasi', place=s['uz'], region=s['region'], lat=s['lat'], lon=s['lon'],
                        time=dt.datetime(int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5])), vis=vis, temp=temp, cls=synop_cls(ww, vis), raw=l.strip()))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--replay-hours', type=float, default=0)
    ap.add_argument('--state', default=''); ap.add_argument('--at', default=''); ap.add_argument('--dem', default='/tmp/live_dem.npz'); ap.add_argument('--fmt', default='h')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    TM = dict(started_utc=now_utc().strftime('%H:%M:%S'))
    rep, errors = [], []
    win = max(3.0, a.replay_hours + 1)
    if a.at: win = max(win, (now_utc() - dt.datetime.fromisoformat(a.at.replace('Z', ''))).total_seconds() / 3600 + 2)   # an earlier time: fetch back far enough
    for name, f in (('METAR', metars), ('SYNOP', synops)):
        try: rep += f(win)
        except Exception as e: errors.append(f'{name}: {type(e).__name__}')
    TM['fetched_utc'] = now_utc().strftime('%H:%M:%S'); TM['fetch_s'] = round(time.time() - T_START, 1)
    utc = now_utc()
    if a.at:   # the reports up to that time only, seen from 10 minutes after it (to rebuild an earlier post)
        AT = dt.datetime.fromisoformat(a.at.replace('Z', '')); rep = [o for o in rep if o['time'] <= AT]; utc = AT + dt.timedelta(minutes=10)
    if not rep:
        json.dump(dict(status='no_data', errors=errors, times=TM), open(out / 'live.json', 'w'), ensure_ascii=False, indent=1); print('no data:', errors); return
    # the freshest report of each station; the fresh window (or the replay window)
    last = {}
    for o in sorted(rep, key=lambda o: o['time']): last[o['id']] = o
    fresh_lim = {'METAR': 75, 'SPECI': 75, 'SYNOP': 70}   # only fresh: an older report is not shown at all
    reporting = [o for o in last.values() if (utc - o['time']).total_seconds() <= fresh_lim[o['src']] * 60]
    if a.replay_hours:   # the test on real past reports: the latest report WITH the phenomenon of each station within the window
        cand = {}
        for o in sorted(rep, key=lambda o: o['time']):
            if o['cls'] and (utc - o['time']).total_seconds() <= a.replay_hours * 3600: cand[o['id']] = o
        events = list(cand.values())
    else:
        events = [o for o in reporting if o['cls']]
    # careful checks (the owner, 27.12.2026: «данные проверяй тщательно»): a phenomenon is kept only when the report agrees with itself
    def checked(o):
        ok, why_ = [], []
        for c_ in o['cls']:
            if o['temp'] is not None and not -45 <= o['temp'] <= 45: why_.append('temperature out of range'); continue
            if c_ in ('fog', 'fogd', 'fzfg'):
                if o['vis'] is None: why_.append('fog without visibility'); continue
                if o['vis'] >= 1000: why_.append('fog but visibility ≥ 1000 m'); continue
                if c_ == 'fzfg' and o['temp'] is not None and o['temp'] > 0: why_.append('freezing fog above 0°'); continue
            if c_.startswith('snow') or c_ == 'mix':
                if o['temp'] is not None and o['temp'] >= 4: why_.append('snow at ≥ +4°'); continue
            ok.append(c_)
        if o['id'] in MOUNTAIN and any(c_ in ('fog', 'fogd', 'fzfg') for c_ in ok):
            ok = [c_ for c_ in ok if c_ not in ('fog', 'fogd', 'fzfg')]; why_.append('mountain station: fog there is the cloud on the mountain')
        return ok, why_
    rejected = []
    for e in events:
        e['cls'], w_ = checked(e)
        if w_: rejected.append(dict(id=e['id'], place=e['place'], why=w_, raw=e['raw'][:120]))
    events = [e for e in events if e['cls']]
    allr = [dict(id=o['id'], src=o['src'], place=o['place'], time_local=LOC(o['time']).strftime('%H:%M'), age_min=round((utc - o['time']).total_seconds() / 60),
                 vis=o['vis'], temp=o['temp'], cls=o['cls'], raw=o['raw'][:140]) for o in sorted(last.values(), key=lambda o: (o['src'] == 'SYNOP', o['place']))]
    st = dict(rejected=rejected, all_latest=allr, stations_reporting=len(reporting), stations_total=len(AIR) + len(json.load(open(HERE / 'stations_uz.json'))), errors=errors)
    if not events:
        stt = 'none' if not errors else 'partial_data'   # a failed source is never «no phenomenon»
        json.dump(dict(status=stt, note='fresh reports have no fog or snow' + ('' if not errors else ' — but a source failed, so this is NOT a confirmed absence'), **st, times=TM), open(out / 'live.json', 'w'), ensure_ascii=False, indent=1)
        print('no fog or snow in', len(reporting), 'fresh reports'); return
    for e in events:
        e['c'] = max(e['cls'], key=lambda c: RANK[c]); e['mountain'] = e['id'] in MOUNTAIN
        if e['mountain']: e['src_uz'] = e['src_uz'].replace(' meteostansiyasi', ' tog‘ meteostansiyasi')
    # the same place twice (an airport and a station within 15 km): the airport's report
    keep = []
    for e in sorted(events, key=lambda e: (e['src'] == 'SYNOP', -RANK[e['c']])):
        if not any(math.hypot(e['lat'] - k['lat'], (e['lon'] - k['lon']) * 0.75) * 111 < 15 for k in keep): keep.append(e)
    events = sorted(keep, key=lambda e: (-RANK[e['c']], e['vis'] if e['vis'] is not None else 1e9))
    # not again for the same reports; a new film only when it got worse or new
    S = json.load(open(a.state)) if a.state and pathlib.Path(a.state).exists() else {}
    def worse(e):
        p = S.get(e['id'])
        if not p: return 'new'
        if p['time'] == e['time'].strftime('%Y-%m-%dT%H:%MZ'): return None
        if KIND[e['c']] != KIND[p['c']] and RANK[e['c']] >= 1: return 'new phenomenon'
        if RANK[e['c']] > RANK[p['c']]: return 'stronger'
        th = lambda v: sum(v is not None and v < x for x in (1000, 500, 200))
        if th(e['vis']) > th(p['vis']): return 'visibility worse'
        return None
    why = {e['id']: worse(e) for e in events}
    if not a.replay_hours and not a.at and not any(why.values()):
        json.dump(dict(status='repeat', note='nothing new since the last post', **st, times=TM), open(out / 'live.json', 'w'), ensure_ascii=False, indent=1); print('nothing new'); return
    # the scenario: up to 4 places in the film, all in the text
    shown = events[:4]
    yaw = {'fog': 20, 'snow': 15}
    INT = {'snow1': 'kuchsiz', 'snow2': 'o‘rtacha', 'snow3': 'kuchli'}
    EV = [dict(kind=KIND[e['c']], lon=e['lon'], lat=e['lat'], place_uz=e['place'], region_uz=e['region'], src_uz=e['src_uz'], vis=e['vis'],
               temp=e['temp'], time=LOC(e['time']).strftime('%H:%M'), radius=16 if KIND[e['c']] in ('fog', 'frz_fog') else 22,
               src_kind='synop' if e['src'] == 'SYNOP' else 'metar', src_short=e['src'], intensity=INT.get(e['c']), wind=[0.7, 0.25]) for e in shown]
    cities = []; nightl = not (7 <= LOC(utc).hour < 18)
    evp = {e['id'] for e in events}
    for o in last.values():
        if o['src'] != 'SYNOP' and (utc - o['time']).total_seconds() <= 75 * 60 and o['id'] not in evp:
            cities.append(dict(name_uz=o['place'], lon=o['lon'], lat=o['lat'], temp=o['temp'], n8=o.get('n8'), mist=o.get('mist', False), night=nightl))
    # the other regions' line (real reports only)
    oth = [c for c in cities if c['temp'] is not None]
    ncl = sum(1 for c in cities if (c['n8'] or 0) >= 6); nmi = sum(1 for c in cities if c['mist'])
    sky = 'asosan bulutli' if ncl >= max(1, len(cities) / 2) else 'qisman bulutli' if ncl else 'ochiq'
    others_line = f"Havo {sky}" + (', g‘ubor' if nmi >= 2 else '')
    others_nar = None
    if oth:
        def tv2(t): r = round(t); return 'nol daraja' if r == 0 else f'{son_uz(r)} daraja {"sovuq" if r < 0 else "iliq"}'
        pick = []
        for nm in ('Toshkent',): pick += [c for c in oth if c['name_uz'] == nm]
        lo, hi = min(oth, key=lambda c: c['temp']), max(oth, key=lambda c: c['temp'])
        for c in (lo, hi):
            if c not in pick: pick.append(c)
        others_nar = f"Boshqa hududlarda havo {sky}" + (', ayrim joylarda g‘ubor' if nmi >= 2 else '') + '. ' + ', '.join(f"{c['name_uz']}da {tv2(c['temp'])}" for c in pick) + '.'
        others_nar = others_nar[0] + others_nar[1:]
    lons = [e['lon'] for e in shown]; lats = [e['lat'] for e in shown]
    span = max(max(lons) - min(lons), (max(lats) - min(lats)) * 1.3, 2.0)
    tobs = max(e['time'] for e in events)
    _k = {KIND[e['c']] for e in events}; _f = bool(_k & {'fog', 'frz_fog'}); _s = bool(_k - {'fog', 'frz_fog'})
    title = 'Qor va tuman' if _f and _s else 'Tuman' if _f else 'Qor yog‘moqda'

    SC = dict(others=bool(cities), others_line=others_line, name='osmon_live', title_uz=title, time=LOC(tobs).strftime('%Y-%m-%dT%H:%M'), demo=False, events=EV, cities=cities,
              overview=[(max(lons) + min(lons)) / 2, (max(lats) + min(lats)) / 2], ov_dist=min(2300, 650 + span * 260))
    json.dump(SC, open(out / 'scenario.json', 'w'), ensure_ascii=False, indent=1)
    # the narration (Broadcast 3.0, the owner's brief 27.12.2026 22:27): «Bugun O‘zbekistonda …» first, only the main facts, one sentence per group
    def tv(t): r = round(t); return 'nol daraja' if r == 0 else f'{son_uz(r)} daraja {"sovuq" if r < 0 else "iliq"}'
    PH = {'fzfg': 'muzlovchi tuman', 'fog': 'tuman', 'fogd': 'quyuq tuman', 'snow1': 'kuchsiz qor', 'snow2': 'qor', 'snow3': 'kuchli qor', 'mix': 'qor aralash yomg‘ir'}
    VERB = lambda c: 'kuzatilmoqda' if c in ('fzfg', 'fog', 'fogd') else 'yog‘moqda'
    where = lambda e: f"{e['place']} {'tog‘ meteostansiyasida' if e.get('mountain') else 'meteostansiyasida' if e['src'] == 'SYNOP' else 'aeroportida'}"
    def grp(ev, km=170):
        G_ = []
        for e in ev:
            for g in G_:
                if any(math.hypot((e['lon'] - f['lon']) * 84, (e['lat'] - f['lat']) * 111) < km for f in g): g.append(e); break
            else: G_.append([e])
        return G_
    G = grp(shown); VALLEY = {'Andijon viloyati', 'Farg‘ona viloyati', 'Namangan viloyati'}
    def area(g):
        if len(g) > 1 and all(e['region'] in VALLEY for e in g): return 'Farg‘ona vodiysining ayrim hududlarida'
        if len(g) > 1: return ' va '.join(e['place'] for e in g) + ' hududlarida'
        return where(g[0])
    def phr(g):
        cs = []
        for e in g:
            if PH[e['c']] not in cs: cs.append(PH[e['c']])
        return ' va '.join(cs), VERB(g[0]['c'])
    def temps(g):
        ts = sorted({abs(round(e['temp'])) for e in g if e['temp'] is not None}); sg = [round(e['temp']) for e in g if e['temp'] is not None]
        if not ts: return ''
        if all(x < 0 for x in sg) or all(x > 0 for x in sg):
            w_ = 'sovuq' if sg[0] < 0 else 'iliq'
            return f"Havo harorati {son_uz(ts[0])} daraja {w_}." if len(ts) == 1 else f"Havo harorati {son_uz(ts[0])}-{son_uz(ts[-1])} daraja {w_}."
        return 'Havo harorati ' + ', '.join(f"{e['place']}da {tv(e['temp'])}" for e in g if e['temp'] is not None) + '.'
    def detail(g):
        vis = [e for e in g if e['vis'] is not None and e['vis'] < 1000]
        s_ = ''
        if len(vis) == 1: s_ = f"Ko‘rinish masofasi {son_uz(vis[0]['vis'])} metrni tashkil etmoqda. " if len(g) == 1 else f"{where(vis[0])} ko‘rinish masofasi {son_uz(vis[0]['vis'])} metrni tashkil etmoqda. "
        elif len(vis) >= 2: s_ = f"{where(vis[0])} ko‘rinish masofasi {son_uz(vis[0]['vis'])} metrni, " + ', '.join(f"{where(e)} esa {son_uz(e['vis'])} metrni" for e in vis[1:]) + ' tashkil etmoqda. '
        return (s_ + temps(g)).strip()
    T_ = soat_uz(LOC(tobs))
    if len(G) == 1:
        ph_, vb = phr(G[0]); first = f"Bugun O‘zbekistonda {T_} {area(G[0])} {ph_} {vb}."
    else:
        ph_, vb = phr(shown); first = f"Bugun O‘zbekistonda {T_} ayrim hududlarda {ph_} {vb}."
    rest = events[4:]
    LINES = [('open', first)]
    for g in G:
        d0 = detail(g)
        if len(G) > 1: ph_, vb = phr(g); d0 = f"{area(g)[0].upper() + area(g)[1:]} {ph_} {vb}. " + d0
        LINES.append(('grp', d0.strip()))
    if rest: LINES[-1] = ('grp', LINES[-1][1] + ' Shuningdek, ' + ', '.join(e['place'] + 'da' for e in rest) + ' ham kuzatilmoqda.')
    if others_nar and cities:
        sh = f"Boshqa hududlarda havo {sky}."
        tk = [c for c in oth if c['name_uz'] == 'Toshkent']
        if tk: sh = sh[:-1] + f", Toshkentda {tv(tk[0]['temp'])}."
        LINES.append(('oth', sh))
    tv0 = time.time(); DUR = speak([t_ for _, t_ in LINES], out / 'vo')
    TM['voice_s'] = round(time.time() - tv0, 1)
    d_ = lambda i: DUR[i] if DUR and DUR[i] else 0.0
    # the film timed to the voice: the opening (country) → each group (camera 2.2 s, then the cards) → the others → the end card (2 s)
    NAR = [dict(t=0.3, text=LINES[0][1], d=d_(0))]
    secs_open = min(4.0, max(2.6, d_(0) - 1.0))       # the headline may run on into the camera's move to the first group
    t0_ = secs_open; gsec = []
    for gi in range(len(G)):
        st_ = max(t0_ + 2.6, NAR[-1]['t'] + NAR[-1]['d'] + 0.35)
        NAR.append(dict(t=round(st_, 2), text=LINES[1 + gi][1], d=d_(1 + gi)))
        gsec.append(round(max(6.8, st_ + d_(1 + gi) + 0.8 - t0_), 2)); t0_ += gsec[-1]
    oth_secs = 0.0
    if LINES[-1][0] == 'oth':
        st_ = max(t0_ + 1.6, NAR[-1]['t'] + NAR[-1]['d'] + 0.3); NAR.append(dict(t=round(st_, 2), text=LINES[-1][1], d=d_(len(LINES) - 1)))
        oth_secs = round(max(5.6, st_ + d_(len(LINES) - 1) + 0.6 - t0_), 2)
    SC['secs_open'] = round(secs_open, 2); SC['group_secs'] = gsec; SC['secs_others'] = oth_secs
    _w = {'fzfg': 'Muzlovchi tuman', 'fog': 'Tuman', 'fogd': 'Quyuq tuman', 'snow1': 'Kuchsiz qor', 'snow2': 'Qor', 'snow3': 'Kuchli qor', 'mix': 'Qor aralash yomg‘ir'}
    SC['headline'] = ' va '.join(dict.fromkeys(_w[e['c']] for e in events)) + ' · ' + (', '.join(e['place'] for e in shown) if len(shown) <= 3 else f"{len(events)} ta joy")
    json.dump(SC, open(out / 'scenario.json', 'w'), ensure_ascii=False, indent=1)
    cap = [f"🔴 OSMON LIVE · Joriy ob-havo", f"🕒 {LOC(tobs):%d.%m.%Y %H:%M} holatiga", '']
    for e in events:
        b = f"• {e['place']} ({e['region']}): {WORD[e['c']]}"
        if e['vis'] is not None: b += f", ko‘rinish {e['vis']} m" if e['vis'] < 1000 else f", ko‘rinish {e['vis'] / 1000:.1f} km".replace('.', ',')
        if e['temp'] is not None: b += f", {('+' if round(e['temp']) > 0 else '−' if round(e['temp']) < 0 else '')}{abs(round(e['temp']))}°"
        b += f" — {e['src_uz']}, {LOC(e['time']):%H:%M}"
        cap.append(b)
    if cities:
        cap += ['', '☁️ Boshqa hududlarda (aeroportlar, ' + LOC(tobs).strftime('%H:%M') + '):']
        sk = lambda c: ('ochiq' if c['n8'] == 0 else 'qisman bulutli' if (c['n8'] or 0) <= 5 else 'bulutli' if c['n8'] is not None else '') + (', g‘ubor' if c['mist'] else '')
        cap.append(' · '.join(f"{c['name_uz']} {('+' if round(c['temp']) > 0 else '−' if round(c['temp']) < 0 else '')}{abs(round(c['temp']))}° {sk(c)}".strip() for c in oth))
    cap += ['', 'Faqat tasdiqlangan haqiqiy kuzatuvlar: aeroportlar va meteostansiyalar (xalqaro ochiq ma’lumotlar).']
    if a.replay_hours: cap.insert(1, '⚠️ SINOV: bugungi haqiqiy kuzatuvlar asosida (kanalga emas)')
    # the channel post (HTML, ≤ 1024 characters)
    EMO = {'fog': '🌫', 'fogd': '🌫', 'fzfg': '🌫❄️', 'snow1': '🌨', 'snow2': '🌨', 'snow3': '❄️🌨', 'mix': '🌧❄️'}
    sg = lambda t: ('+' if round(t) > 0 else '−' if round(t) < 0 else '') + f'{abs(round(t))}°'
    H = ['#muhimhabar', '', '🔴 <b>OSMON LIVE · Joriy ob-havo</b>', f"🕒 <b>{LOC(tobs):%d.%m.%Y}, soat {LOC(tobs):%H:%M}</b> holatiga", '']
    for e in events:
        H.append(f"{EMO[e['c']]} <b>{e['place']}</b> ({e['region']}) — <b>{WORD[e['c']]}</b>")
        bits = []
        if e['vis'] is not None: bits.append('👁 ko‘rinish ' + (f"{e['vis']} m" if e['vis'] < 1000 else f"{e['vis'] / 1000:.1f} km".replace('.', ',')))
        if e['temp'] is not None: bits.append(f"🌡 {sg(e['temp'])}")
        if bits: H.append('      ' + ' · '.join(bits))
        H.append(f"      <i>📡 {e['src_uz']}, {LOC(e['time']):%H:%M}</i>")
    if oth:
        H += ['', f"☁️ <b>Boshqa hududlarda</b> ({LOC(tobs):%H:%M}):"]
        sk2 = lambda c: ('☀️' if not nightl else '🌙') if c['n8'] == 0 else '🌤' if (c['n8'] or 0) <= 2 else '⛅️' if (c['n8'] or 0) <= 5 else '☁️' if c['n8'] is not None else ''
        H.append('\n'.join(f"{c['name_uz']} {sk2(c)} {sg(c['temp'])}".replace('  ', ' ') for c in sorted(oth, key=lambda c: c['name_uz'] != 'Toshkent')))   # each city on its own line (the owner, 27.12.2026)
    H += ['', '✅ <i>Faqat tasdiqlangan haqiqiy kuzatuvlar: aeroportlar va meteostansiyalar (xalqaro ochiq ma’lumotlar).</i>', '', '📲 @osmon_obhavo']
    cap_html = '\n'.join(H)
    if len(cap_html) > 1024 and oth:          # too long: the other regions as names and temperatures only, then fewer of them
        k = next(i for i, x in enumerate(H) if x.startswith('☁️ <b>Boshqa'))
        for n in range(len(oth), 0, -1):
            H[k + 1] = '\n'.join(f"{c['name_uz']} {sg(c['temp'])}" for c in sorted(oth, key=lambda c: c['name_uz'] != 'Toshkent')[:n]); cap_html = '\n'.join(H)
            if len(cap_html) <= 1024: break
    cap_html = cap_html[:1024]
    meta = dict(name='osmon_live', narration=NAR)
    json.dump(meta, open(out / 'osmon_live.json', 'w'), ensure_ascii=False, indent=1)
    vo = dict(ok=False)
    if DUR and all(DUR):
        try:
            ins, flt = [], []
            for i_, n_ in enumerate(NAR):
                k_ = [t_ for _, t_ in LINES].index(n_['text']); ins += ['-i', str(out / 'vo' / f'{k_}.mp3')]; ms = int(n_['t'] * 1000)
                flt.append(f'[{i_}:a]aresample=48000,highpass=f=70,adelay={ms}|{ms}[a{i_}]')
            fc = ';'.join(flt) + ';' + ''.join(f'[a{i_}]' for i_ in range(len(NAR))) + f'amix=inputs={len(NAR)}:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000[a]'
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *ins, '-filter_complex', fc, '-map', '[a]', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', str(out / 'voice.m4a')], check=True, timeout=60)
            vo['ok'] = True
        except Exception as e: vo['err'] = str(e)[:200]
    t = time.time()
    subprocess.run([sys.executable, str(HERE / 'live3d.py'), str(out), '--scenario', str(out / 'scenario.json'), '--fmt', a.fmt, '--fast', '--scale', '0.4', '--cache', a.dem,
                    '--timing', str(out / 'render.json')] + (['--scale', os.environ['OSMON_SCALE']] if os.environ.get('OSMON_SCALE') else []), check=True)
    TM['film_s'] = round(time.time() - t, 1); TM['film_ready_utc'] = now_utc().strftime('%H:%M:%S')
    film = out / f'osmon_live_{a.fmt}.mp4'; fin = out / f'OSMON_LIVE_{a.fmt}.mp4'
    if vo.get('ok'):
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(film), '-i', str(out / 'voice.m4a'), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'copy', str(fin)], check=True)   # the film is longer than the voice by design: nothing cut
    else: film.rename(fin)
    TM['ready_utc'] = now_utc().strftime('%H:%M:%S'); TM['total_s'] = round(time.time() - T_START, 1)
    TM['latest_obs_local'] = LOC(tobs).strftime('%H:%M'); TM['latest_obs_age_min_at_ready'] = round((now_utc() - tobs).total_seconds() / 60, 1)
    new_state = dict(S); [new_state.__setitem__(e['id'], dict(time=e['time'].strftime('%Y-%m-%dT%H:%MZ'), c=e['c'], vis=e['vis'])) for e in events]
    json.dump(new_state, open(out / 'state.json', 'w'), indent=1)
    json.dump(dict(status='film', replay=bool(a.replay_hours), why=why, **st, events=[dict(id=e['id'], src=e['src'], place=e['place'], region=e['region'], c=e['c'], vis=e['vis'], temp=e['temp'],
              time_local=LOC(e['time']).strftime('%d.%m %H:%M'), raw=e['raw']) for e in events], caption='\n'.join(cap), caption_html=cap_html, narration=NAR, voice=vo, times=TM),
              open(out / 'live.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(TM, ensure_ascii=False))


if __name__ == '__main__':
    main()
