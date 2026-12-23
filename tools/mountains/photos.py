"""Osmon «Погода в горах» — the photos: real, freely licensed photos of each place from Wikimedia Commons, kept locally (branch mtn-photos).

  candidates: python photos.py find out/   → candidates.json + contact sheets (sheet_<id>.jpg) for a person to check that each photo shows the place
  fetch:      python photos.py fetch out/  → photos/<id>_<season>.jpg (2160×3840, 9:16, cropped — never stretched) + photos.json (author, licence, source)

Only CC0 / public domain / CC BY / CC BY-SA files; the author, the licence and the file page are kept for the credit line.
Uses the Commons API (https://commons.wikimedia.org/w/api.php) with a descriptive User-Agent, as Wikimedia asks.
"""
import json, sys, re, io, pathlib, html, time
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

API = 'https://commons.wikimedia.org/w/api.php'
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo; weather channel; photos with credit)'}
HERE = pathlib.Path(__file__).resolve().parent
OK = re.compile(r'^(cc0|public domain|pd|cc by(-sa)? ?[1-4]\.0|cc by(-sa)?)', re.I)


def season(m):
    return {12: 'winter', 1: 'winter', 2: 'winter', 3: 'spring', 4: 'spring', 5: 'spring', 6: 'summer', 7: 'summer', 8: 'summer'}.get(m, 'autumn')


def search(q, n=80):
    p = dict(action='query', format='json', generator='search', gsrnamespace=6, gsrsearch=q, gsrlimit=n,
             prop='imageinfo', iiprop='url|size|mime|extmetadata', iiurlwidth=640)
    for k in range(6):   # Wikimedia throttles bursts: wait and retry
        r = requests.get(API, params=p, headers=UA, timeout=60)
        j = r.json() if r.ok else {}
        if r.ok and 'error' not in j: return list((j.get('query') or {}).get('pages', {}).values())
        print('  commons busy:', r.status_code, (j.get('error') or {}).get('code'), '— retry', flush=True); time.sleep(5 * (k + 1))
    return []


def clean(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s or '')).strip()


def find(out, winter=False):
    """winter=True: only the places with no winter photo yet, searched with winter words; their sheets are sheet_winter_<id>.jpg"""
    L = json.load(open(HERE / 'locations.json'))['locations']; out.mkdir(parents=True, exist_ok=True)
    res = json.load(open(out / 'candidates.json')) if (out / 'candidates.json').exists() else {}
    for loc in L:
        if winter:
            if 'winter' in (loc.get('photos') or {}): continue
        elif loc.get('photos') or res.get(loc['id']): continue   # already chosen or already searched
        seen = {}
        qs = [f'{q} {w}' for q in loc['commons_queries'] for w in ('winter', 'snow', 'зима')] + loc['commons_queries'] if winter else loc['commons_queries']
        for q in qs:
            for pg in search(q):
                ii = (pg.get('imageinfo') or [{}])[0]; md = ii.get('extmetadata') or {}
                lic = clean((md.get('LicenseShortName') or {}).get('value'))
                if ii.get('mime') != 'image/jpeg' or not OK.match(lic): continue
                w, h = ii.get('width', 0), ii.get('height', 0)
                if max(w, h) < (1800 if winter else 2400): continue
                dto = clean((md.get('DateTimeOriginal') or {}).get('value'))
                m = re.search(r'\d{4}[-:](\d{2})', dto); mon = int(m.group(1)) if m else None
                seen[pg['title']] = dict(title=pg['title'], page=ii.get('descriptionurl'), url=ii.get('url'), thumb=ii.get('thumburl'), w=w, h=h,
                                         license=lic, license_url=clean((md.get('LicenseUrl') or {}).get('value')),
                                         author=clean((md.get('Artist') or {}).get('value'))[:120], date=dto[:10],
                                         season=season(mon) if mon else None, desc=clean((md.get('ImageDescription') or {}).get('value'))[:200])
            time.sleep(2)
        snowy = lambda x: x['season'] == 'winter' or bool(re.search(r'winter|snow|зим|снег|qish', (x['title'] + x['desc']).lower()))
        c = sorted(seen.values(), key=lambda x: (not snowy(x), -x['w'] * x['h']))[:32 if winter else 24]
        res[('winter_' if winter else '') + loc['id']] = c; print(loc['id'], len(seen), 'free large jpegs;', sum(1 for x in c if x['season'] == 'winter'), 'winter in the top', len(c))
        # the contact sheet: numbered thumbnails with season, size and licence, to check by eye that they show the place
        tiles = []
        for i, x in enumerate(c):
            try:
                im = Image.open(io.BytesIO(requests.get(x['thumb'], headers=UA, timeout=60).content)).convert('RGB'); im.thumbnail((400, 300))
            except Exception: continue
            t = Image.new('RGB', (400, 340), 'white'); t.paste(im, ((400 - im.width) // 2, 0)); d = ImageDraw.Draw(t)
            d.text((6, 304), f"#{i} {x['season'] or '?'} {x['date']} {x['w']}x{x['h']}", fill='black'); d.text((6, 320), x['license'][:40], fill='black'); tiles.append(t)
            time.sleep(0.3)
        if tiles:
            cols = 4; rows = (len(tiles) + cols - 1) // cols; S = Image.new('RGB', (cols * 400, rows * 340), 'white')
            for i, t in enumerate(tiles): S.paste(t, ((i % cols) * 400, (i // cols) * 340))
            S.save(out / f"sheet_{'winter_' if winter else ''}{loc['id']}.jpg", quality=85)
    json.dump(res, open(out / 'candidates.json', 'w'), ensure_ascii=False, indent=1)


def fetch(out):
    """the chosen photos (locations.json → photos: {season: {title, focus_x}}) → 2160×3840, cropped around focus_x (0…1), never stretched"""
    L = json.load(open(HERE / 'locations.json'))['locations']; d = out / 'photos'; d.mkdir(parents=True, exist_ok=True)
    meta = json.load(open(out / 'photos.json')) if (out / 'photos.json').exists() else {}
    for loc in L:
        for sea, ch in (loc.get('photos') or {}).items():
            name = f"{loc['id']}_{sea}.jpg"
            if name in meta and (d / name).exists() and meta[name]['title'] == ch['title']: continue   # kept: not downloaded again
            p = dict(action='query', format='json', titles=ch['title'], prop='imageinfo', iiprop='url|size|extmetadata')
            pg = list(requests.get(API, params=p, headers=UA, timeout=60).json()['query']['pages'].values())[0]; ii = pg['imageinfo'][0]; md = ii['extmetadata']
            im = Image.open(io.BytesIO(requests.get(ii['url'], headers=UA, timeout=300).content)); im = ImageOps.exif_transpose(im).convert('RGB')
            W, H = im.size; tw = min(W, int(H * 9 / 16)); th = int(tw * 16 / 9)
            fx = ch.get('focus_x', 0.5); x0 = int(min(max(fx * W - tw / 2, 0), W - tw)); y0 = int((H - th) * ch.get('focus_y', 0.5))
            im = im.crop((x0, y0, x0 + tw, y0 + th))
            if im.width > 2160: im = im.resize((2160, 3840), Image.LANCZOS)   # same 9:16 proportions: only scaled, never stretched
            im.save(d / name, quality=92)
            meta[name] = dict(title=ch['title'], page=ii['descriptionurl'], license=clean(md['LicenseShortName']['value']),
                              author=clean((md.get('Artist') or {}).get('value'))[:120], size=[im.width, im.height], source_size=[W, H])
            print(name, im.size, 'from', (W, H), meta[name]['license'], '·', meta[name]['author']); time.sleep(1)
    json.dump(meta, open(out / 'photos.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    {'find': find, 'find_winter': lambda o: find(o, True), 'fetch': fetch}[sys.argv[1]](pathlib.Path(sys.argv[2]))
