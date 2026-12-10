"""The decade forecast (ECMWF EC46) as a video in the look of the air-quality video: Uzbekistan large on the left, the 14 regions
filled with the class colour, a circle with the value on each, the list of the regions on the right, the decade in the map's corner,
the explanation on the video, a professional anomaly legend under the map (cooler ◄ anomaly ► warmer).
Per decade two scenes: the temperature anomaly (°C against 1991–2020) and the precipitation in % of the normal.
Usage: python -m forecast.dvideo out ec46_2026-12.json ec46_2027-01.json [--langs uz,ru,en]  →  out/dvid_{lang}.mp4, out/dvid.json"""
import sys, os, json, math, pathlib, shutil, subprocess, tempfile, argparse, datetime as dt, multiprocessing as mp
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, FancyBboxPatch
from matplotlib.collections import LineCollection

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import air_video as AV  # the common layout: the map, the legend, the list, the corner time, the explanation
import prob15_video as PV

W, H, DPI = PV.W, PV.H, PV.DPI
MAP, LA0, LA1, EXT, COSL = AV.MAP, AV.LA0, AV.LA1, AV.EXT, AV.COSL
# the anomaly classes (°C) and their colours: blue (cooler) … red (warmer), the two ends open
TA = [-8, -6, -4, -3, -2, -1, 0, 1, 2, 3, 4, 6, 8]
TA_C = ['#08306b', '#1c5fa8', '#3d85c6', '#6aaed6', '#9ecae1', '#c6dbef', '#f7f7f7', '#fdd0a2', '#fca36b', '#f16b3f', '#d93a26', '#a50f15', '#67000d', '#3d0008']
# the precipitation, % of the normal: brown (drier) … green / blue (wetter)
PA = [25, 50, 75, 90, 110, 125, 150, 200]
PA_C = ['#7a4a1d', '#a6713a', '#d2a560', '#ecd7a4', '#f4f1e8', '#b9e0b0', '#6cc08a', '#2f9b8f', '#1f6ea8']
# precipitation on the map: the decade's total, mm — the rain colours of the 72-hour radar (pale blue … green … yellow … red)
PM = [2, 5, 10, 15, 20, 30, 40, 60, 80]
PM_C = ['#eef6ff', '#bfe0ff', '#7fc4ff', '#4aa3ff', '#18b6b0', '#3fd06f', '#c6e03a', '#ffc02b', '#ff8a1f', '#f0452b']
# snow: the chance in the decade, % — the snow colours of the 72-hour radar (pale lilac … deep violet)
SA = [10, 30, 50, 70, 90]
SA_C = ['#f4eefc', '#e3d2ff', '#c9acf7', '#a682ea', '#7d53d9', '#4f2398']
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
TX = {'uz': dict(plo='Yog‘in kam', pmm='O‘n kunlik yog‘in (mm)', phi='Yog‘in ko‘p', sl='Viloyatlar · qor', sls='qor ehtimoli · qor qalinligi · kunlar', slo='Qor kam ehtimol', spr='Qor ehtimoli (%)', shi='Qor ehtimoli yuqori', s='Qor', ns='ECMWF EC46 prognozi: o‘n kunlikda qayerda qor\nyog‘ish ehtimoli yuqori, %. Qanchalik to‘q binafsha\nbo‘lsa, qor shunchalik ehtimolli.', sm='sm', dy='kun',sn='qor', title='O‘n kunlik prognoz · ECMWF', t='Harorat', p='Yog‘in', dec='o‘n kunlik', cool='Me’yordan sovuqroq', warm='Me’yordan iliqroq', anom='Farq (°C)',
                 dry='Me’yordan qurg‘oqroq', wet='Me’yordan namroq', pct='Me’yorga nisbatan (%)', lt='Viloyatlar · harorat', lts='o‘rtacha harorat · me’yordan farq',
                 lp='Viloyatlar · yog‘in', lps='mm · me’yorga nisbatan %', nt='ECMWF EC46 prognozi: o‘n kunlikning o‘rtacha harorati\nme’yordan (1991–2020) qanchaga farq qiladi.\nQizil — iliqroq, ko‘k — sovuqroq; ramkada — viloyat.',
                 np='ECMWF EC46 prognozi: o‘n kunda qayerga qancha yog‘in\ntushadi (mm). Ramkada — viloyat bo‘yicha mm;\nbinafsha ramka — qor ehtimoli 50% dan yuqori.', rel=['ishonchlilik yuqori', 'ishonchlilik o‘rtacha', 'ishonchlilik past'],
                 intro1='O‘n kunlik prognoz', intro2='ECMWF EC46 · 14 viloyat bo‘yicha', end1='Shahringiz uchun prognoz', end2='Telegram-botda: @ObHavo_ECMWF_bot', src='ECMWF EC46 · ERA5-Land me’yori 1991–2020'),
      'ru': dict(plo='Осадков мало', pmm='Осадки за декаду (мм)', phi='Осадков много', sl='Области · снег', sls='вероятность снега · толщина · дни', slo='Снег маловероятен', spr='Вероятность снега (%)', shi='Снег вероятен', s='Снег', ns='Прогноз ECMWF EC46: где снег за декаду вероятнее, %.\nЧем темнее фиолетовый, тем вероятнее снег.', sm='см', dy='дн.',sn='снег', title='Прогноз по декадам · ECMWF', t='Температура', p='Осадки', dec='декада', cool='Холоднее нормы', warm='Теплее нормы', anom='Аномалия (°C)',
                 dry='Суше нормы', wet='Влажнее нормы', pct='В % от нормы', lt='Области · температура', lts='средняя температура · отклонение от нормы',
                 lp='Области · осадки', lps='мм · % от нормы', nt='Прогноз ECMWF EC46: насколько средняя температура\nдекады отличается от нормы (1991–2020).\nКрасное — теплее, синее — холоднее.',
                 np='Прогноз ECMWF EC46: где и сколько осадков выпадет\nза декаду (мм). В рамке — мм по области;\nфиолетовая рамка — снег вероятен (больше 50%).', rel=['надёжность высокая', 'надёжность средняя', 'надёжность низкая'],
                 intro1='Прогноз по декадам', intro2='ECMWF EC46 · по 14 областям', end1='Прогноз для вашего города', end2='в Telegram-боте @ObHavo_ECMWF_bot', src='ECMWF EC46 · норма ERA5-Land 1991–2020'),
      'en': dict(plo='Little precipitation', pmm='Ten-day total (mm)', phi='A lot of precipitation', sl='Regions · snow', sls='chance of snow · depth · days', slo='Snow unlikely', spr='Chance of snow (%)', shi='Snow likely', s='Snow', ns='ECMWF EC46: the chance of snow in the ten days, %.\nThe deeper the violet, the likelier the snow.', sm='cm', dy='days',sn='snow', title='Ten-day outlook · ECMWF', t='Temperature', p='Precipitation', dec='ten days', cool='Cooler than average', warm='Warmer than average', anom='Anomaly (°C)',
                 dry='Drier than average', wet='Wetter than average', pct='% of normal', lt='Regions · temperature', lts='mean temperature · anomaly',
                 lp='Regions · precipitation', lps='mm · % of normal', nt='ECMWF EC46: how far the ten-day mean temperature\nis from the 1991–2020 normal.\nRed — warmer, blue — cooler.',
                 np='ECMWF EC46: where and how much precipitation falls\nin the ten days (mm). In the frame — the region, mm;\nviolet frame — snow likely (over 50%).', rel=['high reliability', 'medium reliability', 'low reliability'],
                 intro1='Ten-day outlook', intro2='ECMWF EC46 · 14 regions', end1='The forecast for your town', end2='Telegram bot: @ObHavo_ECMWF_bot', src='ECMWF EC46 · ERA5-Land normal 1991–2020')}
CTX = {}


def field(daily, start, end, kind):
    """the decade on the EC46 points (0.5°): kind 'p' — the total, mm; 's' — the chance of at least one day of snow, %; → (lon, lat, grid) smooth, or None"""
    from scipy.ndimage import zoom, gaussian_filter, distance_transform_edt
    if not daily: return None
    ix = [i for i, d in enumerate(daily['days']) if start <= d <= end]
    if len(ix) < 5: return None
    lats, lons = np.array(daily['lats']), np.array(daily['lons']); G = np.full((len(lats), len(lons)), np.nan)
    for n, (la, lo) in enumerate(daily['points']):
        i, j = int(np.argmin(abs(lats - la))), int(np.argmin(abs(lons - lo)))
        if kind == 'p': G[i, j] = float(np.nansum([daily['p'][n][k] for k in ix]))
        else: G[i, j] = 100.0 * (1.0 - float(np.prod([1.0 - min(1.0, max(0.0, daily['ps'][n][k] or 0)) for k in ix])))
    m = np.isnan(G); idx = distance_transform_edt(m, return_distances=False, return_indices=True); G = G[tuple(idx)]  # beyond the border: the nearest point (it is clipped anyway)
    if lats[0] > lats[-1]: lats, G = lats[::-1], G[::-1]
    if lons[0] > lons[-1]: lons, G = lons[::-1], G[:, ::-1]
    U = 6; Z = gaussian_filter(zoom(G, U, order=1), 2.0)
    return np.linspace(lons[0], lons[-1], Z.shape[1]), np.linspace(lats[0], lats[-1], Z.shape[0]), Z


def tfield(daily, start, end, regs, rings):
    """the temperature anomaly as a smooth field between the regions (each region's calibrated anomaly at its centre, blended by distance):
    an anomaly is large-scale, and the raw model points would only show the mountains (their own climate), not the anomaly; → (lon, lat, grid) or None"""
    pts = [(float(np.mean(np.vstack(rings[k])[:, 0])), float(np.mean(np.vstack(rings[k])[:, 1])), regs[k]) for k in range(len(regs)) if regs[k] is not None and rings[k]]
    if len(pts) < 3: return None
    lon = np.linspace(55, 74, 380); lat = np.linspace(36.5, 46.2, 200); LO, LA = np.meshgrid(lon, lat); num = np.zeros_like(LO); den = np.zeros_like(LO)
    for x, y, v in pts:
        w = 1.0 / (((LO - x) * COSL) ** 2 + (LA - y) ** 2 + 0.15) ** 1.5; num += w * v; den += w
    return lon, lat, num / den


def klass(v, edges):
    return int(np.searchsorted(edges, v, side='right'))


def legend_anom(fig, X, which):
    """the legend under the map, as on the big weather services: the words at the two ends, the title in the middle, equal boxes, open ends as arrows, the edges under the joints"""
    E, C = {'t': (TA, TA_C), 'p': (PM, PM_C), 's': (SA, SA_C)}[which]; n = len(C); x0, w, y, h = 0.03, 0.38, 0.052, 0.022; bw = w / n
    fig.patches.append(FancyBboxPatch((x0 - 0.012, y - 0.034), w + 0.024, 0.098, boxstyle='round,pad=0,rounding_size=0.006', transform=fig.transFigure, fc='#ffffffee', ec='#14233a1f', lw=1, zorder=10))
    for i, c in enumerate(C):
        xa = x0 + i * bw
        if i == 0: fig.patches.append(Polygon([(xa, y + h / 2), (xa + bw, y), (xa + bw, y + h)], closed=True, transform=fig.transFigure, fc=c, ec='none', zorder=11))
        elif i == n - 1: fig.patches.append(Polygon([(xa, y), (xa + bw, y + h / 2), (xa, y + h)], closed=True, transform=fig.transFigure, fc=c, ec='none', zorder=11))
        else: fig.patches.append(Rectangle((xa + 0.0006, y), bw - 0.0012, h, transform=fig.transFigure, fc=c, ec='#14233a14' if c.lower() in ('#f7f7f7', '#f4f1e8') else 'none', lw=0.6, zorder=11))
    for i, v in enumerate(E): fig.text(x0 + (i + 1) * bw, y - 0.006, f'{v:+d}'.replace('+0', '0').replace('-', '−') if which == 't' else f'{v}', fontsize=10, color='#2b3a4d', ha='center', va='top', zorder=12)
    lo, mid, hi = {'t': (X['cool'], X['anom'], X['warm']), 'p': (X['plo'], X['pmm'], X['phi']), 's': (X['slo'], X['spr'], X['shi'])}[which]
    fig.text(x0, y + h + 0.008, lo, fontsize=11.5, color={'t': C[1], 'p': '#3b7fc4', 's': '#7a6a99'}[which], fontweight='semibold', ha='left', va='bottom', zorder=12)
    fig.text(x0 + w / 2, y + h + 0.008, mid, fontsize=12, color='#14233a', fontweight='bold', ha='center', va='bottom', zorder=12)
    fig.text(x0 + w, y + h + 0.008, hi, fontsize=11.5, color=C[-3], fontweight='semibold', ha='right', va='bottom', zorder=12)


def dec_label(dec, L):
    s, e = dt.date.fromisoformat(dec['start']), dt.date.fromisoformat(dec['end'])
    return f"{s.day}–{e.day} {MON[L][s.month - 1]}" if L != 'uz' else f"{s.day}–{e.day}-{MON[L][s.month - 1]}"


def prime(lang):
    """the place of every region's label, found ONCE per language before the frames are drawn, with both explanations, the longest
    corner text and the legend in place — so the names never move from scene to scene"""
    X = TX[lang]; fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI)
    ax = fig.add_axes(MAP); ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL); ax.axis('off'); ax._geoframe_done = True
    AV.note(ax, X['nt']); AV.note(ax, X['np']); AV.corner_time(ax, '21–31-sentabr', X['rel'][2] + ' · 3-o‘n kunlik'); legend_anom(fig, X, 't')
    AV.place_regions(fig, ax, 'dv' + lang, half=(27, 14)); plt.close(fig)


def draw(job):
    lang, i = job; C = CTX; fr = C['frames'][lang][i]; X = TX[lang]
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor('white')
    ax = fig.add_axes(MAP); ax.set_xlim(*EXT); ax.set_ylim(LA0, LA1); ax.set_aspect(1 / COSL); ax.axis('off'); ax._geoframe_done = True
    for r in C['sea']: ax.fill(r[:, 0], r[:, 1], fc=PV.SEA, ec='#b9cfe3', lw=0.6, zorder=0.5)
    if C['relief'] is not None: ax.imshow(C['relief'], extent=(EXT[0], EXT[1], LA0, LA1), origin='upper', interpolation='bilinear', aspect='auto', zorder=0.6)
    sc = fr['scene']; d = sc['d']; which = sc['w']; L = 'ru' if lang == 'ru' else 'uz'
    vals = sc['vals']  # per REG14: (main value, the second, the class colour) or None
    a_in = fr.get('fill', 1.0)
    if sc.get('field') is not None:  # where it falls: the field in the legend's classes, clipped to Uzbekistan's border
        from matplotlib.patches import PathPatch; from matplotlib.path import Path as MP
        lo_, la_, Z = sc['field']; E, CC = {'t': (TA, TA_C), 'p': (PM, PM_C), 's': (SA, SA_C)}[which]
        cs = ax.contourf(lo_, la_, Z, levels=[-1e9] + E + [1e9], colors=CC, alpha=0.92 * a_in, antialiased=True, zorder=2)
        clip = PathPatch(MP.make_compound_path(*[MP(np.asarray(r_)) for r_ in C['uzrings']]), transform=ax.transData, fc='none', ec='none'); ax.add_patch(clip); cs.set_clip_path(clip)
    else:
        for k, rings in enumerate(C['rings']):
            v = vals[k]
            for r_ in rings: ax.add_patch(Polygon(r_, closed=True, fc=v[2] if v else '#e6eaef', ec='none', alpha=0.92 * a_in, zorder=2))
    for rings, col, lw, z in C['borders']: ax.add_collection(LineCollection(rings, colors=col, linewidths=lw, zorder=z, capstyle='round', joinstyle='round'))
    AV.note(ax, {'t': X['nt'], 'p': X['np'], 's': X['ns']}[which])
    AV.corner_time(ax, f"{dec_label(d, lang)}", f"{sc['n']}-{X['dec']} · {X['rel'][sc['rel']]}" if lang == 'uz' else f"{sc['n']}-я {X['dec']} · {X['rel'][sc['rel']]}" if lang == 'ru' else f"{X['rel'][sc['rel']]}")
    legend_anom(fig, X, which)
    POS = AV.place_regions(fig, ax, 'dv' + lang, half=(27, 14))
    shown = fr.get('shown', 14)
    for k, q in enumerate(AV.REG14):
        if k >= shown or vals[k] is None: continue
        v = vals[k]; txt = (f'{v[0]:+.1f}'.replace('-', '−') if which == 't' else f"{v[0]:.0f} {'мм' if lang == 'ru' else 'mm'}" if which == 'p' else f'{v[0]:.0f}%')
        if lang == 'ru': txt = txt.replace('.', ',')
        snow = which == 'p' and v[3] >= 0.5  # snow likely: the value in a violet frame (the snow colour of the radar)
        ax.annotate(txt, (q[3], q[4]), ha='center', va='center', fontsize=10.5, fontweight='bold', color='#14233a', zorder=8.5,
                    bbox=dict(boxstyle='round,pad=0.32,rounding_size=0.8', fc='#efe7ff' if snow else 'white', ec='#6535c0' if snow else PV.ORANGE if k == 9 else '#14233a33', lw=2.2 if snow or k == 9 else 1))
        ax.annotate(q[2] if lang == 'ru' else q[1], (q[3], q[4]), xytext=POS[k][:2], textcoords='offset pixels', ha=POS[k][2], va=POS[k][3], fontsize=12.5, fontweight='semibold', color='#26364d', zorder=9,
                    bbox=dict(boxstyle='round,pad=0.28,rounding_size=0.7', fc='#ffffffd9', ec='none'))
    f1 = (lambda x: f'{x:+.1f}°'.replace('.', ',').replace('-', '−')) if lang == 'ru' else (lambda x: f'{x:+.1f}°'.replace('-', '−'))
    rows = []
    for k in sc['order']:
        v = vals[k]; nm = AV.REG14[k][2] if lang == 'ru' else AV.REG14[k][1]
        if which == 't': rows.append((nm, abs(v[0]), f"{v[3]:.0f}° · {f1(v[0])}".replace('-', '−'), v[2], k == 9))
        elif which == 's': rows.append((nm, v[0] / 100, f"{v[0]:.0f}%" + (f" · ~{v[1]:.0f} {X['sm']} · {max(1, round(v[3]))} {X['dy']}" if v[1] >= 0.5 else ''), v[2], k == 9))
        else: rows.append((nm, min(v[1], 250) / 250, (f"{v[0]:.0f} mm · {v[1]:.0f}%" if lang != 'ru' else f"{v[0]:.0f} мм · {v[1]:.0f}%") + (f" · {X['sn']} {v[3] * 100:.0f}%" if v[3] >= 0.3 else ''), v[2], k == 9))
    AV.side_list(fig, {'t': X['lt'], 'p': X['lp'], 's': X['sl']}[which], {'t': X['lts'], 'p': X['lps'], 's': X['sls']}[which], rows, 6.0 if which == 't' else 1.0, bw={'t': 0.07, 'p': 0.03, 's': 0.05}[which])
    fig.text(0.728, 0.06, X['src'], fontsize=10.5, color='#5b6b7e', va='center'); fig.text(0.728, 0.032, '@osmon_obhavo · @ObHavo_ECMWF_bot', fontsize=11, fontweight='semibold', color='#26364d', va='center')
    AV.head(fig, f"{X['title']} · {X[which]}", None, '', fr['prog'])
    if fr.get('card') in ('intro', 'end'):
        a = fr.get('a', 1.0); fig.patches.append(Rectangle((0, 0), 1, 0.903, transform=fig.transFigure, fc='white', alpha=0.94 * a, ec='none', zorder=30))
        fig.text(0.5, 0.64, 'osmon', fontsize=44, fontweight='bold', color=PV.NAVY, ha='center', va='center', alpha=a, zorder=31)
        if a > 0.5: PV.mark(fig, 0.5, 0.78, 105, ink=PV.NAVY, rings=(20, 32, 44), zorder=31)
        t1, t2 = (X['intro1'], X['intro2']) if fr['card'] == 'intro' else (X['end1'], X['end2'])
        fig.text(0.5, 0.56, t1, fontsize=40, fontweight='bold', color=PV.INK, ha='center', va='center', alpha=a, zorder=31)
        fig.text(0.5, 0.49, t2, fontsize=26, color=PV.MUTED, ha='center', va='center', alpha=a, zorder=31)
    if os.environ.get('LAYOUT_CHECK') and not fr.get('card'): AV.layout_check(fig, f'dv {lang}:{i}')
    fig.savefig(pathlib.Path(C['dir'][lang]) / f'{i:04d}.png', dpi=DPI, facecolor='white'); plt.close(fig)


def encode(lang, out):
    fd = pathlib.Path(CTX['dir'][lang]); F = CTX['frames'][lang]
    (fd / 'list.txt').write_text(''.join(f"file '{i:04d}.png'\nduration {fr['d']}\n" for i, fr in enumerate(F)) + f"file '{len(F) - 1:04d}.png'\n")
    dst = pathlib.Path(out) / f'dvid_{lang}.mp4'; tmp = dst.with_name('.' + dst.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(fd / 'list.txt'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-map', '0:v', '-map', '1:a',
                    '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-crf', '20', '-maxrate', '2500k', '-bufsize', '5000k', '-preset', 'slow', '-tune', 'animation',
                    '-c:a', 'aac', '-b:a', '48k', '-shortest', '-movflags', '+faststart', str(tmp)], check=True)
    tmp.replace(dst); shutil.rmtree(fd); return f'{dst} {dst.stat().st_size // 1024} KB'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('fc', nargs='+'); ap.add_argument('--langs', default='uz,ru,en'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); langs = a.langs.split(',')
    GA = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']; G = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']; WAT = json.load(open(ROOT / 'prob' / 'geo_water.json'))
    rings = [[] for _ in AV.REG14]
    for a1 in GA['adm1']:
        k = AV.reg_of(a1['name']['ru'])
        if k is not None: rings[k] += [np.asarray(r) for r in a1['r']]
    scenes = []; summary = []
    for f in a.fc:
        dp = pathlib.Path(f).with_name(pathlib.Path(f).name.replace('ec46_', 'ec46daily_')); daily = json.load(open(dp)) if dp.exists() else None
        fc = json.load(open(f)); T = {AV.reg_of(t['name']['ru']): t for t in fc['territories'] if t['id'] != 'UZ'}; U = next(t for t in fc['territories'] if t['id'] == 'UZ')
        for di, dec in enumerate(fc['decades']):
            if not U['decades'][di]: continue
            u = U['decades'][di]; r_ = u.get('skill_t_r') or 0; rel = 0 if r_ >= 0.6 else 1 if r_ >= 0.35 else 2
            vt = [None] * 14; vp = [None] * 14
            for k in range(14):
                x = T.get(k) and T[k]['decades'][di]
                if not x: continue
                vt[k] = (x['t_anom'], 0, TA_C[klass(x['t_anom'], TA)], x['t_med']); vp[k] = (x['p_med'], x['p_pct'], PA_C[klass(x['p_pct'], PA)], x.get('snow_prob') or 0, x.get('snow_cm') or 0)
            ok = [k for k in range(14) if vt[k]]
            scenes.append(dict(d=dec, n=di + 1, w='t', vals=vt, rel=rel, order=sorted(ok, key=lambda k: -vt[k][0]), field=tfield(daily, dec['start'], dec['end'], [v[0] if v else None for v in vt], rings)))
            scenes.append(dict(d=dec, n=di + 1, w='p', vals=vp, rel=rel, order=sorted(ok, key=lambda k: -vp[k][0]), field=field(daily, dec['start'], dec['end'], 'p')))
            vs = [None] * 14
            for k in range(14):
                x = T.get(k) and T[k]['decades'][di]
                if x: vs[k] = ((x.get('snow_prob') or 0) * 100, x.get('snow_cm') or 0, SA_C[klass((x.get('snow_prob') or 0) * 100, SA)], x.get('snow_days') or 0)
            scenes.append(dict(d=dec, n=di + 1, w='s', vals=vs, rel=rel, order=sorted(ok, key=lambda k: -vs[k][0]), field=field(daily, dec['start'], dec['end'], 's')))
            summary.append(dict(run=fc['meta'].get('run'), start=dec['start'], end=dec['end'], n=di + 1, t_anom=u['t_anom'], t_med=u['t_med'], p_med=u['p_med'], p_pct=u['p_pct'], snow_prob=u.get('snow_prob'), rel=rel, comment=u.get('comment')))
    if not scenes: print('no decades'); return
    borders = [([np.asarray(r) for k, c in G.items() if k != 'UZ' for r in c['rings']], '#a3acb6', 1.0, 3), ([np.asarray(r) for a1 in GA['adm1'] for r in a1['r']], '#ffffff', 1.1, 3.05),
               ([np.asarray(r) for r in G['UZ']['rings']], '#1c2633', 2.4, 3.3)]
    CTX.update(uzrings=G['UZ']['rings'], sea=[np.asarray(r) for r in WAT['ocean']] + [np.asarray(l_['r']) for l_ in WAT['lakes']], borders=borders, rings=rings, relief=PV.relief_layer(EXT[0], EXT[1], LA0, LA1), frames={}, dir={})
    for lang in langs:
        F = []; ns = len(scenes)
        for si, sc in enumerate(scenes):
            p0 = si / ns
            F += [dict(scene=sc, fill=x, shown=0, prog=p0, d=0.06) for x in np.linspace(0.2, 1, 6)]
            F += [dict(scene=sc, fill=1.0, shown=k + 1, prog=p0 + (k + 1) / 14 / ns * 0.3, d=0.05) for k in range(14)]
            F += [dict(scene=sc, fill=1.0, shown=14, prog=p0 + 0.3 / ns, d=4.2)]
        intro = [dict(F[0], card='intro', a=1.0, d=1.6)] + [dict(F[0], card='intro', a=float(x), d=0.07) for x in np.linspace(1, 0, 8)[1:]]
        CTX['frames'][lang] = intro + F + [dict(F[-1], card='end', a=1.0, d=3.0)]; CTX['dir'][lang] = tempfile.mkdtemp()
    for l in langs: prime(l)  # before the workers fork: they all get the same places
    jobs = [(l, i) for l in langs for i in range(len(CTX['frames'][l]))]
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        list(pool.imap_unordered(draw, jobs, chunksize=4))
        for l in langs: print(pool.apply(encode, (l, str(out))), flush=True)
    json.dump(dict(made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), decades=summary), open(out / 'dvid.json', 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
