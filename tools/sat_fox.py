"""«Sun'iy yo'ldosh · bugun» — the day's satellite film over Central Asia, Fox-Weather style: a sharp grey picture full frame,
thin borders, a data strip at the bottom (date | time UTC | satellite | channel), the brand badge top left, a progress line.
Meteosat IODC (EUMETSAT): the visible channel (vis006) for the daylight hours of the day; infrared (ir108, cold = bright) if there is no visible one.
Usage: python tools/sat_fox.py out.mp4 [--fixture]   → out.mp4 (1920x1080, ~12 s, silent AAC track) + out.json (frame times)"""
import sys, os, io, json, re, math, shutil, subprocess, tempfile, pathlib, datetime as dt, concurrent.futures as cf
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
W, H, FOOT = 1920, 1080, 84
MH = H - FOOT                                   # the picture's height
LAT0, LAT1 = 35.8, 46.4
LON0 = 52.0; LON1 = LON0 + (LAT1 - LAT0) * (W / MH) / math.cos(math.radians(41))   # equal scale in both axes (at 41°N)
WMS = 'https://view.eumetsat.int/geoserver'
FD = '/usr/share/fonts/opentype/inter/'
TASH = 5
FIX = '--fixture' in sys.argv
OUT = pathlib.Path([a for a in sys.argv[1:] if not a.startswith('--')][0])


def F(w, s):
    for p in (f'{FD}Inter-{w}.otf', f'/usr/share/fonts/truetype/inter/Inter-{w}.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()


UZN = {'Tashkent': 'Toshkent', 'Fergana': 'Farg‘ona', 'Namangan': 'Namangan', 'Samarkand': 'Samarqand', 'Andijan': 'Andijon', 'Bukhara': 'Buxoro', 'Nukus': 'Nukus', 'Qarshi': 'Qarshi', 'Jizzakh': 'Jizzax', 'Urgench': 'Urganch', 'Termez': 'Termiz', 'Navoi': 'Navoiy'}


def px(lon, lat): return ((lon - LON0) / (LON1 - LON0) * W, (LAT1 - lat) / (LAT1 - LAT0) * MH)


def latest(layer):
    t = requests.get(f"{WMS}/{layer.replace(':', '/')}/wms", params=dict(service='WMS', request='GetCapabilities', version='1.3.0'), timeout=90).text
    m = re.search(r'<Dimension[^>]*name="time"[^>]*default="([^"]+)"', t)
    return dt.datetime.fromisoformat(m.group(1).replace('Z', '+00:00')) if m else None


def get(layer, t):
    for _ in range(3):
        try:
            r = requests.get(f'{WMS}/wms', params=dict(service='WMS', version='1.3.0', request='GetMap', layers=layer, styles='', crs='EPSG:4326', bbox=f'{LAT0},{LON0},{LAT1},{LON1}',
                                                       width=W, height=MH, format='image/jpeg', time=t.strftime('%Y-%m-%dT%H:%M:%SZ')), timeout=120)
            if r.ok and r.headers.get('content-type', '').startswith('image'): return Image.open(io.BytesIO(r.content)).convert('L')
        except Exception as e: print('retry', layer, t, e, flush=True)
    return None


def sun_alt(t, lat, lon):
    n = t.timetuple().tm_yday + (t.hour + t.minute / 60) / 24
    decl = math.radians(-23.44 * math.cos(math.radians(360 / 365 * (n + 10))))
    ha = math.radians(((t.hour + t.minute / 60) * 15 + lon - 180) % 360 - 180 + 0)
    la = math.radians(lat)
    return math.degrees(math.asin(math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)))


def borders():
    g = json.load(open(ROOT / 'prob' / 'geo_prob.json'))
    segs = []
    for c in g['countries'].values():
        for ring in c['rings']:
            if any(LON0 - 2 < p[0] < LON1 + 2 and LAT0 - 2 < p[1] < LAT1 + 2 for p in ring): segs.append([px(*p) for p in ring])
    return segs, [p for p in g['places'] if LON0 + 0.5 < p['lon'] < LON1 - 0.5 and LAT0 + 0.4 < p['lat'] < LAT1 - 0.4 and p.get('iso') in ('UZ',) and p.get('rank', 9) <= 4]


def grade(im, vis):
    """Contrast like a broadcast picture: stretch, a gentle curve, a little sharpening."""
    a = np.asarray(im, float) / 255
    if not vis: a = a  # infrared: the service gives cold = bright already
    lo, hi = np.percentile(a, 2), np.percentile(a, 99.6)
    a = np.clip((a - lo) / max(hi - lo, 1e-3), 0, 1) ** (0.9 if vis else 0.8)
    return Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.UnsharpMask(radius=2.2, percent=90, threshold=2))


def fixture_frames(n):
    rng = np.random.default_rng(3); base = rng.random((MH // 24, W // 24)); out = []
    for k in range(n):
        s = np.roll(base, k * 2, axis=1); im = Image.fromarray((s * 255).astype(np.uint8)).resize((W, MH), Image.BICUBIC)
        out.append(im.filter(ImageFilter.GaussianBlur(6)))
    return out


def main():
    now = dt.datetime.now(dt.timezone.utc)
    if FIX:
        times = [now.replace(hour=3, minute=0, second=0, microsecond=0) + dt.timedelta(minutes=15 * i) for i in range(36)]; imgs = fixture_frames(36); vis = True
    else:
        day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
        vis = True; end = None
        try: end = latest('msg_iodc:vis006')
        except Exception as e: print('vis006', e, flush=True)
        if not end: vis = False; end = latest('msg_iodc:ir108')
        layer = 'msg_iodc:vis006' if vis else 'msg_iodc:ir108'
        t = end.replace(second=0, microsecond=0, minute=end.minute - end.minute % 15)
        # the daylight hours of the day (sun over Tashkent higher than 6°); at night / in the infrared: the last 9 hours
        if vis:
            ts = [t - dt.timedelta(minutes=15 * i) for i in range(0, 4 * 14)]
            ts = [x for x in ts if x >= day0 and sun_alt(x, 41.3, 69.3) > 6][:36][::-1]
        if not vis or len(ts) < 12:
            if vis: print('too few daylight frames, infrared', flush=True)
            vis = False; layer = 'msg_iodc:ir108'; end = latest(layer) or end
            t = end.replace(second=0, microsecond=0, minute=end.minute - end.minute % 15); ts = [t - dt.timedelta(minutes=15 * i) for i in range(36)][::-1]
        with cf.ThreadPoolExecutor(8) as pool: got = list(pool.map(lambda x: get(layer, x), ts))
        keep = [(x, g) for x, g in zip(ts, got) if g is not None]
        if len(keep) < 8: raise SystemExit(f'only {len(keep)} frames')
        times, imgs = [k[0] for k in keep], [k[1] for k in keep]
        print('frames', len(keep), layer, times[0], times[-1], flush=True)
    imgs = [grade(i, vis) for i in imgs]
    segs, towns = borders()
    # the static layer: borders + town labels + badge, drawn once
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for s in segs:
        if len(s) > 1: d.line(s, fill=(255, 255, 255, 120), width=2, joint='curve')
    fo = F('Medium', 24)
    for p in towns:
        x, y = px(p['lon'], p['lat']); d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 255, 255, 230))
        d.text((x + 10, y - 14), UZN.get(p['en'], p['en']), font=fo, fill=(255, 255, 255, 235), stroke_width=3, stroke_fill=(10, 20, 40, 190))
    # badge top left
    bd = Image.new('RGBA', (W, H), (0, 0, 0, 0)); b = ImageDraw.Draw(bd)
    b.rounded_rectangle((36, 34, 470, 112), 14, fill=(11, 29, 58, 235), outline=(255, 255, 255, 90), width=2)
    b.text((58, 44), 'OSMON', font=F('ExtraBold', 40), fill=(255, 255, 255, 255)); b.text((218, 44), 'OB-HAVO', font=F('ExtraBold', 40), fill=(255, 196, 61, 255))
    b.text((58, 90), 'ECMWF · METEOSAT', font=F('SemiBold', 15), fill=(190, 205, 230, 255))
    ov = Image.alpha_composite(ov, bd)
    # the strip
    strip = Image.new('RGBA', (W, FOOT), (9, 16, 33, 255)); sd = ImageDraw.Draw(strip)
    chan = 'Visible 0.6 µm' if vis else 'Infrared 10.8 µm'
    fm = F('SemiBold', 30); fs = F('Medium', 26)
    tmp = pathlib.Path(tempfile.mkdtemp()); n = 0; SUB = 3; FPS = 12
    def frame(i, a, prog):
        base = Image.blend(imgs[i], imgs[min(i + 1, len(imgs) - 1)], a).convert('RGBA').resize((W, MH))
        fr = Image.new('RGBA', (W, H), (0, 0, 0, 255)); fr.paste(base, (0, 0))
        g = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.rectangle((0, 0, W, 150), fill=(0, 0, 0, 0))
        fr = Image.alpha_composite(fr, ov)
        st = strip.copy(); s = ImageDraw.Draw(st)
        ti = times[i]; tl = ti + dt.timedelta(hours=TASH)
        s.text((36, 14), f"{ti:%Y-%m-%d}  |  {ti:%H:%M} UTC  ({tl:%H:%M} Toshkent)", font=fm, fill=(255, 255, 255, 255))
        s.text((36, 50), f"Meteosat IODC  ·  {chan}  ·  EUMETSAT", font=fs, fill=(160, 178, 210, 255))
        r = '@osmon_obhavo   @ObHavo_ECMWF_bot'; s.text((W - 36 - s.textlength(r, font=fm), 28), r, font=fm, fill=(255, 196, 61, 255))
        s.rectangle((0, 0, int(W * prog), 6), fill=(139, 92, 246, 255))
        fr.paste(st, (0, MH))
        return fr.convert('RGB')
    total = len(imgs) * SUB
    for i in range(len(imgs)):
        for k in range(SUB):
            frame(i, k / SUB, (i * SUB + k) / total).save(tmp / f'f{n:05d}.jpg', quality=92); n += 1
    last = frame(len(imgs) - 1, 0, 1.0)
    for _ in range(FPS * 2): last.save(tmp / f'f{n:05d}.jpg', quality=92); n += 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(tmp / 'f%05d.jpg'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-pix_fmt', 'yuv420p', '-r', '24', '-c:a', 'aac', '-b:a', '32k', '-shortest', '-movflags', '+faststart', str(OUT)], check=True)
    json.dump({'vis': vis, 'first': times[0].isoformat(), 'last': times[-1].isoformat(), 'frames': len(times), 'made': now.isoformat(), 'duration': round(n / FPS)}, open(OUT.with_name('sat.json'), 'w'))
    if FIX: Image.open(tmp / f'f{n // 2:05d}.jpg').save(OUT.with_suffix('.jpg'))
    shutil.rmtree(tmp, ignore_errors=True)
    print('done', n, 'frames', flush=True)


main()
