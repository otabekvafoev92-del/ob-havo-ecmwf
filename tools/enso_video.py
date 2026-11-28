"""El Niño: how the Pacific warmed — sea surface temperature anomaly (NOAA OISST v2.1, daily, via ERDDAP) from June to now,
animated, with the Niño 3.4 index counting up; a title, a card with what it means, and the channel's end card.
Usage: python3 tools/enso_video.py OUTDIR [uz,ru] [--fake]
Writes OUTDIR/enso_<lang>.mp4 and OUTDIR/enso.json (latest date, Niño 3.4)."""
import io, json, math, pathlib, subprocess, sys, tempfile, shutil, datetime as dt
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT / 'prob'))
from brand import mark  # noqa: E402

W, H, DPI, FPS = 1920, 1080, 100, 30
NAVY, AMBER = '#0B2545', '#FFB020'
LON0, LON1, LAT0, LAT1 = 110.0, 290.0, -35.0, 35.0
START = dt.date(2026, 6, 1)
CMAP = LinearSegmentedColormap.from_list('anom', [(0, '#16326e'), (0.2, '#3f78c2'), (0.38, '#bcd5ee'), (0.5, '#f4f6f8'),
                                                  (0.62, '#f7c58f'), (0.75, '#ef7a3b'), (0.88, '#c42a1e'), (1, '#5e0a1e')])
VMIN, VMAX = -4.0, 4.0

TX = {
    'uz': dict(title='El Niño 2026', sub='Tinch okeani qizimoqda', head='Okean suvi harorati: odatdagidan farq',
               nino='Niño 3.4 indeksi', unit='°C odatdagidan', legend='odatdagidan sovuq · issiq, °C',
               warm='odatdagidan\n+{v}° issiq', months=['yan', 'fev', 'mar', 'apr', 'may', 'iyun', 'iyul', 'avg', 'sen', 'okt', 'noy', 'dek'],
               card_t='Bu nimani anglatadi?',
               card=['Kuchli El Niño bahorgacha davom etishi kutilmoqda — NOAA: ehtimol 83% dan yuqori',
                     '2026-yil oktabri — kuzatuvlar tarixidagi eng issiq oktabr (Copernicus)',
                     'O‘zbekistonda El Niño yillari qish va bahor ko‘pincha namroq bo‘ladi — lekin bu kafolat emas'],
               src='Ma’lumot: NOAA OISST v2.1, NOAA CPC, Copernicus C3S', more='Kundalik prognoz — kanalda va botda'),
    'ru': dict(title='Эль-Ниньо 2026', sub='Тихий океан нагревается', head='Температура воды в океане: отклонение от нормы',
               nino='Индекс Niño 3.4', unit='°C выше нормы', legend='холоднее · теплее нормы, °C',
               warm='теплее нормы\nна +{v}°', months=['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'],
               card_t='Что это значит?',
               card=['Сильный Эль-Ниньо продержится до весны — NOAA: вероятность выше 83%',
                     'Октябрь 2026 — самый тёплый октябрь за всю историю наблюдений (Copernicus)',
                     'В Узбекистане в годы Эль-Ниньо зима и весна часто влажнее — но это не гарантия'],
               src='Данные: NOAA OISST v2.1, NOAA CPC, Copernicus C3S', more='Ежедневный прогноз — в канале и боте'),
}


# ---- data
def fetch(fake=False):
    """[(date, 2-D anomaly on lat×lon)], lats, lons — every 3rd day since START, 1° grid over the Pacific."""
    if fake:
        lons = np.arange(LON0, LON1 + 0.1, 1.0); lats = np.arange(LAT0, LAT1 + 0.1, 1.0); LO, LA = np.meshgrid(lons, lats)
        out = []; d = START
        while d <= dt.date(2026, 11, 25):
            k = (d - START).days / 177
            f = (0.6 + 3.8 * k) * np.exp(-((LA / 6) ** 2) - ((LO - 250) / 35) ** 2) + 0.4 * np.sin(LO / 9 + k * 6) * np.exp(-(LA / 25) ** 2) - 0.8 * np.exp(-((LA + 20) / 6) ** 2 - ((LO - 160) / 20) ** 2)
            out.append((d, f)); d += dt.timedelta(days=3)
        return out, lats, lons
    import requests, xarray as xr
    url = ('https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg.nc?anom'
           f'[({START.isoformat()}T12:00:00Z):3:(last)][(0.0)][({LAT0 + 0.125}):4:({LAT1})][({LON0 + 0.125}):4:({LON1})]')
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=600); r.raise_for_status(); break
        except Exception as e:
            print('erddap', attempt, e, flush=True)
            if attempt == 2: raise
    ds = xr.open_dataset(io.BytesIO(r.content), engine='scipy')
    a = ds['anom'].squeeze('zlev', drop=True) if 'zlev' in ds['anom'].dims else ds['anom']
    lats, lons = a['latitude'].values, a['longitude'].values
    out = [(dt.date.fromisoformat(str(t)[:10]), np.where(np.isfinite(v), v, np.nan)) for t, v in zip(a['time'].values, a.values)]
    return out, lats, lons


def nino34(f, lats, lons):
    m = (np.abs(lats) <= 5)[:, None] & ((lons >= 190) & (lons <= 240))[None, :]
    return float(np.nanmean(np.where(m, f, np.nan)))


def land_rings():
    b = json.load(open(ROOT / 'site' / 'borders.json'))
    rings = []
    for r in b:
        a = np.asarray(r, float).reshape(-1, 2) / 20.0
        if len(a) < 4: continue
        for sh in (0, 360):
            x = a[:, 0] + sh
            if x.max() < LON0 - 5 or x.min() > LON1 + 5 or a[:, 1].max() < LAT0 - 5 or a[:, 1].min() > LAT1 + 5: continue
            rings.append(np.c_[x, a[:, 1]])
    return rings


# ---- drawing
MAPBOX = [60, 130, 1800, 700]  # x, y (from top), w, h in pixels


def fig_new(bg=NAVY):
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor(bg); return fig


def to_img(fig):
    b = io.BytesIO(); fig.savefig(b, format='raw', dpi=DPI, facecolor=fig.get_facecolor()); plt.close(fig)
    return Image.frombuffer('RGBA', (W, H), b.getvalue(), 'raw', 'RGBA', 0, 1).convert('RGB')


def header(fig, X, sub):
    fig.patches.append(matplotlib.patches.Rectangle((0, 1 - 96 / H), 1, 96 / H, transform=fig.transFigure, color='#081b36', zorder=0))
    mark(fig, 46 / W, 1 - 48 / H, 46)
    fig.text(82 / W, 1 - 48 / H, 'osmon', fontsize=26, fontweight='bold', color='white', va='center')
    fig.text(240 / W, 1 - 48 / H, X['head'], fontsize=24, fontweight='bold', color='white', va='center')
    fig.text(1 - 40 / W, 1 - 48 / H, sub, fontsize=24, fontweight='bold', color='#ffd29c', va='center', ha='right')


def filled(f):  # land cells (NaN) take their neighbours' values, so the coasts are smooth under the land shapes
    g = f.copy()
    for _ in range(6):
        m = ~np.isfinite(g)
        if not m.any(): break
        p = np.pad(g, 1, mode='edge'); nb = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
        with np.errstate(all='ignore'): mean = np.nanmean(nb, 0)
        g[m] = mean[m]
    return np.where(np.isfinite(g), g, 0)


def map_frame(X, field, lats, lons, rings, date, series, k_show, alpha=1.0):
    fig = fig_new(); header(fig, X, f"{date.day} {X['months'][date.month - 1]} {date.year}")
    x, y, w, h = MAPBOX
    ax = fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H]); ax.set_xlim(LON0, LON1); ax.set_ylim(LAT0, LAT1); ax.axis('off')
    ax.set_facecolor('#0d2a52')
    ax.imshow(filled(field), extent=[lons[0], lons[-1], lats[0], lats[-1]], origin='lower', cmap=CMAP, vmin=VMIN, vmax=VMAX,
              interpolation='bicubic', aspect='auto', zorder=1, alpha=alpha)
    for r in rings: ax.fill(r[:, 0], r[:, 1], color='#1d3557', ec='#9fb3c8', lw=0.6, zorder=2)
    # the Niño 3.4 box and the equator
    ax.plot([LON0, LON1], [0, 0], color=NAVY, lw=0.8, alpha=0.35, ls=(0, (4, 4)), zorder=3)
    ax.add_patch(matplotlib.patches.Rectangle((190, -5), 50, 10, fill=False, ec=NAVY, lw=1.8, ls=(0, (5, 3)), zorder=4))
    ax.text(191, 6.8, 'Niño 3.4', color='white', fontsize=14, fontweight='bold', zorder=5, bbox=dict(boxstyle='round,pad=0.25', fc=NAVY, ec='none', alpha=0.85))
    # the warmest spot, labelled once it is clearly warm
    m = np.where(np.isfinite(field), field, -9); iy, ix = np.unravel_index(np.argmax(m[:, (lons > 200)]), m[:, (lons > 200)].shape)
    ix += int(np.argmax(lons > 200)); v = m[iy, ix]
    if v >= 2.0:
        lx, ly = lons[ix], lats[iy]
        ax.annotate(X['warm'].format(v=f'{v:.1f}'.replace('.', ',') if X is TX['ru'] else f'{v:.1f}'), (lx, ly), xytext=(min(max(lx - 42, LON0 + 25), LON1 - 25), min(ly + 22, LAT1 - 8)), color='white',
                    fontsize=19, fontweight='bold', ha='center', zorder=6,
                    arrowprops=dict(arrowstyle='-', color='white', lw=1.4),
                    bbox=dict(boxstyle='round,pad=0.45', fc=(0.75, 0.16, 0.12, 0.92), ec='none'))
    # the colour scale
    cax = fig.add_axes([60 / W, 1 - 880 / H, 520 / W, 18 / H]); cax.imshow(np.linspace(VMIN, VMAX, 256)[None, :], cmap=CMAP, aspect='auto', extent=[VMIN, VMAX, 0, 1]); cax.set_yticks([])
    cax.set_xticks([-4, -2, 0, 2, 4]); cax.set_xticklabels(['−4', '−2', '0', '+2', '+4'], color='white', fontsize=13); cax.tick_params(length=0)
    for s in cax.spines.values(): s.set_visible(False)
    fig.text(60 / W, 1 - 935 / H, X['legend'], color='#c9d6e3', fontsize=15)
    # the Niño 3.4 index: a line that grows, and the number
    d0, v0 = series
    gx = fig.add_axes([700 / W, 1 - 1040 / H, 760 / W, 170 / H]); gx.set_facecolor((1, 1, 1, 0.06))
    n = max(1, k_show); gx.plot(d0[:n], v0[:n], color=AMBER, lw=3); gx.scatter([d0[n - 1]], [v0[n - 1]], color=AMBER, s=40, zorder=3)
    gx.axhline(0.5, color='#ef7a3b', lw=1, ls=(0, (3, 3)), alpha=0.7); gx.axhline(0, color='white', lw=0.6, alpha=0.4)
    gx.set_xlim(d0[0], d0[-1]); gx.set_ylim(min(-0.5, min(v0) - 0.2), max(v0) + 0.4)
    gx.tick_params(colors='#c9d6e3', labelsize=12, length=0)
    ms = sorted({(d.year, d.month) for d in d0}); gx.set_xticks([dt.date(a, b, 1) for a, b in ms if dt.date(a, b, 1) >= d0[0]])
    gx.set_xticklabels([X['months'][b - 1] for a, b in ms if dt.date(a, b, 1) >= d0[0]])
    for s in gx.spines.values(): s.set_visible(False)
    fig.text(700 / W, 1 - 860 / H, X['nino'], color='white', fontsize=17, fontweight='bold')
    val = v0[n - 1]; txt = f"{'+' if val > 0 else ''}{val:.1f}°"
    fig.text(1 - 60 / W, 1 - 960 / H, txt.replace('.', ',') if X is TX['ru'] else txt, color=AMBER, fontsize=82, fontweight='bold', ha='right', va='center')
    fig.text(1 - 60 / W, 1 - 1030 / H, X['unit'], color='#c9d6e3', fontsize=17, ha='right', va='center')
    return to_img(fig)


def title_img(X):
    fig = fig_new()
    mark(fig, 0.5, 0.70, 150)
    fig.text(0.5, 0.50, X['title'], fontsize=88, fontweight='bold', color='white', ha='center', va='center')
    fig.text(0.5, 0.39, X['sub'], fontsize=42, fontweight='bold', color=AMBER, ha='center', va='center')
    return to_img(fig)


def card_img(X):
    fig = fig_new()
    fig.text(0.07, 0.80, X['card_t'], fontsize=56, fontweight='bold', color='white', va='center')
    import textwrap
    cols = ['#4ea3ff', '#ef7a3b', AMBER]
    for i, line in enumerate(X['card']):
        y = 0.60 - i * 0.17
        fig.patches.append(FancyBboxPatch((0.06, y - 0.068), 0.88, 0.136, boxstyle='round,pad=0.006,rounding_size=0.02', transform=fig.transFigure,
                                          fc=(1, 1, 1, 0.08), ec=(1, 1, 1, 0.25), lw=1.5))
        fig.patches.append(matplotlib.patches.Ellipse((0.09, y), 0.014, 0.014 * W / H, transform=fig.transFigure, color=cols[i]))
        fig.text(0.115, y, '\n'.join(textwrap.wrap(line, 70)), fontsize=27, color='white', va='center', fontweight='bold', linespacing=1.35)
    fig.text(0.07, 0.07, X['src'], fontsize=16, color='#9fb3c8')
    return to_img(fig)


def outro_img(X):
    fig = fig_new('white')
    mark(fig, 0.5, 0.66, 160, ink=NAVY, rings=(20, 32, 44))
    fig.text(0.5, 0.47, 'osmon', fontsize=72, fontweight='bold', color=NAVY, ha='center', va='center')
    fig.text(0.5, 0.37, X['more'], fontsize=30, color='#5b6876', ha='center', va='center')
    fig.text(0.5, 0.27, '@osmon_obhavo  ·  @ObHavo_ECMWF_bot', fontsize=30, fontweight='bold', color=NAVY, ha='center', va='center')
    return to_img(fig)


def fade(a, b, f):
    return Image.blend(a, b, max(0.0, min(1.0, f)))


def render(lang, data, lats, lons, out, tmp):
    X = TX[lang]; rings = land_rings()
    dates = [d for d, _ in data]; idx = [nino34(f, lats, lons) for _, f in data]
    fr = tmp / f'f_{lang}'; fr.mkdir(); k = 0
    def put(im):
        nonlocal k; im.save(fr / f'{k:05d}.jpg', quality=92); k += 1
    t_img, c_img, o_img = title_img(X), card_img(X), outro_img(X)
    first = map_frame(X, data[0][1], lats, lons, rings, dates[0], (dates, idx), 1)
    for i in range(int(2.6 * FPS)): put(t_img)
    for i in range(int(0.6 * FPS)): put(fade(t_img, first, i / (0.6 * FPS)))
    # the months go by: ~14 s, the fields blended between the 3-day steps; the last state held 2 s
    n = len(data); steps = int(14 * FPS)
    last = first
    for s in range(steps):
        p = s / (steps - 1) * (n - 1); i0 = int(math.floor(p)); i1 = min(n - 1, i0 + 1); w = p - i0
        f = (1 - w) * data[i0][1] + w * data[i1][1]
        last = map_frame(X, f, lats, lons, rings, dates[i0 if w < 0.5 else i1], (dates, idx), i0 + 1); put(last)
    for i in range(int(2.4 * FPS)): put(last)
    for i in range(int(0.6 * FPS)): put(fade(last, c_img, i / (0.6 * FPS)))
    for i in range(int(6.5 * FPS)): put(c_img)
    for i in range(int(0.5 * FPS)): put(fade(c_img, o_img, i / (0.5 * FPS)))
    for i in range(int(2.8 * FPS)): put(o_img)
    secs = k / FPS
    import music
    music.write(tmp / f'm_{lang}.wav', music.make_calm(secs))
    part = out / f'.enso_{lang}.part.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS), '-i', str(fr / '%05d.jpg'), '-i', str(tmp / f'm_{lang}.wav'), '-map', '0:v', '-map', '1:a',
                    '-vf', 'format=yuv420p', '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(part)], check=True)
    part.replace(out / f'enso_{lang}.mp4'); shutil.rmtree(fr)
    print(out / f'enso_{lang}.mp4', round(secs, 1), 's', flush=True)
    return dates[-1], idx[-1]


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    langs = (sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else 'uz,ru').split(',')
    data, lats, lons = fetch('--fake' in sys.argv)
    print('fields', len(data), data[0][0], '→', data[-1][0], 'grid', len(lats), '×', len(lons), flush=True)
    tmp = pathlib.Path(tempfile.mkdtemp()); meta = {}
    for lang in langs:
        d, v = render(lang, data, lats, lons, out, tmp); meta = {'date': d.isoformat(), 'nino34': round(v, 2)}
    json.dump(meta, open(out / 'enso.json', 'w')); print(meta)


if __name__ == '__main__':
    main()
