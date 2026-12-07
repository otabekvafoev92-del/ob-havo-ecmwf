"""«Movement» video: the ensemble-mean rain and snow over Uzbekistan day by day (EC46 daily fields), with the day's chance of snow and a strip of the days.
python -m forecast.motion DAILY.json OUT.mp4 --lang ru [--from 2026-12-21]"""
import sys, json, argparse, pathlib, datetime as dt
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
import video_template as VT
from video_config import BRAND_COLORS as BC
import matplotlib.colors as mc
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MPath
from scipy import ndimage
from reanalysis.boundaries import uz
from reanalysis.texts.build import num
from forecast.fmap import _paths, card

MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
WD = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'],
      'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
TX = {'ru': dict(t='Прогноз по дням: температура, дождь и снег', sub='ECMWF EC46 · среднее {m} сценариев', snow='Снег', rain='Дождь', ps='вероятность снега', pr='вероятность осадков', avg='в среднем по Узбекистану',
                 mmd='Осадки: дождь и снег', day='сутки', tt='Температура', tl='Температура воздуха (среднесуточная)', mm='мм', ts='Температура (среднесуточная) и осадки', strip='По дням: осадки, мм (дождь / снег) · температура, °C', intro='Дождь и снег по дням', end='Сценарии ансамбля: чем дальше дата, тем грубее детали', uz='Узбекистан'),
      'uz': dict(t='Kunlik prognoz: harorat, yomg‘ir va qor', sub='ECMWF EC46 · {m} ssenariy o‘rtachasi', snow='Qor', rain='Yomg‘ir', ps='qor ehtimoli', pr='yog‘in ehtimoli', avg='O‘zbekiston bo‘yicha o‘rtacha',
                 mmd='Yog‘in: yomg‘ir va qor', day='sutka', tt='Harorat', tl='Havo harorati (sutkalik o‘rtacha)', mm='mm', ts='Harorat (sutkalik o‘rtacha) va yog‘in', strip='Kunlar: yog‘in, mm (yomg‘ir / qor) · harorat, °C', intro='Kunlar bo‘yicha yomg‘ir va qor', end='Ansambl ssenariylari: sana uzoqlashgan sari tafsilot qo‘polroq', uz='O‘zbekiston'),
      'en': dict(t='Day by day: temperature, rain and snow', sub='ECMWF EC46 · mean of {m} scenarios', snow='Snow', rain='Rain', ps='chance of snow', pr='chance of precipitation', avg='average over Uzbekistan',
                 mmd='Precipitation: rain and snow', day='day', tt='Temperature', tl='Air temperature (daily mean)', mm='mm', ts='Temperature (daily mean) and precipitation', strip='By day: precipitation, mm (rain / snow) · temperature, °C', intro='Rain and snow day by day', end='Ensemble scenarios: the further ahead, the coarser the detail', uz='Uzbekistan')}
CITIES = [('Tashkent', 'Toshkent', 'Ташкент', 41.31, 69.28), ('Samarkand', 'Samarqand', 'Самарканд', 39.65, 66.96), ('Bukhara', 'Buxoro', 'Бухара', 39.77, 64.42),
          ('Nukus', 'Nukus', 'Нукус', 42.46, 59.60), ('Urgench', 'Urganch', 'Ургенч', 41.55, 60.63), ('Termez', 'Termiz', 'Термез', 37.22, 67.28), ('Fergana', 'Farg‘ona', 'Фергана', 40.38, 71.79),
          ('Namangan', 'Namangan', 'Наманган', 41.00, 71.67), ('Andijan', 'Andijon', 'Андижан', 40.78, 72.34), ('Karshi', 'Qarshi', 'Карши', 38.86, 65.79), ('Navoi', 'Navoiy', 'Навои', 40.10, 65.38),
          ('Jizzakh', 'Jizzax', 'Джизак', 40.12, 67.84), ('Gulistan', 'Guliston', 'Гулистан', 40.49, 68.78)]
# two layers with discrete classes, so every colour on the map is exactly one class of its legend
PL = [0.5, 1, 2, 3, 5, 10, 20]                                                        # mm/day class edges (the last class is ≥ 20); below 1 mm the temperature layer shows
RAIN_C = ['#e2f4dc', '#c7ebc0', '#8fd18a', '#4caf6a', '#1f8a70', '#1f6fb5', '#173f8a']
SNOW_C = ['#f1edff', '#e9e3ff', '#c9bdf7', '#a08eec', '#7b62e0', '#5536b8', '#3a1f86']
RAIN = mc.ListedColormap(RAIN_C); SNOW = mc.ListedColormap(SNOW_C); PN = mc.BoundaryNorm(PL + [1e9], len(PL))
TL = list(range(-14, 17, 2))                                                     # °C class edges, below −14 and above +16 are the end classes
T_C = ['#4e6d87', '#5f7f99', '#7393ab', '#89a8bd', '#a1bdce', '#bad2de', '#d3e5ec', '#eaf4f4',
       '#fdf4cc', '#fde6a6', '#fcd27f', '#f9b860', '#f49a4c', '#ea7a3f', '#da5934', '#c23d2c', '#a3282a']
TCM = mc.ListedColormap(T_C[1:-1]); TCM.set_under(T_C[0]); TCM.set_over(T_C[-1]); TN = mc.BoundaryNorm(TL, TCM.N)
UP = 16


def grids(D):
    """(days, lat, lon) arrays of rain-ish total, snow water and chance of snow on the full rectangle, nearest-filled outside the points (clipped later to the border)."""
    la, lo = np.array(D['lats']), np.array(D['lons']); n = len(D['days']); idx = [(int(np.argmin(abs(la - a))), int(np.argmin(abs(lo - b)))) for a, b in D['points']]
    def g(key, scale=1.0):
        A = np.full((n, len(la), len(lo)), np.nan)
        for k, (i, j) in enumerate(idx): A[:, i, j] = np.array(D[key][k], float) * scale
        miss = np.isnan(A[0]); _, (ii, jj) = ndimage.distance_transform_edt(miss, return_indices=True)
        return A[:, ii, jj]
    return g('p'), g('s', 1 / 0.7), g('ps'), la, lo, g('t')


def layer_p(p, sw):
    """precipitation layer: rain or snow class colour where ≥ 0.2 mm/day (snow where most of the water falls as snow), transparent elsewhere"""
    snow = (sw >= 0.5 * p); r = RAIN(PN(p)); s_ = SNOW(PN(p)); c = np.where(snow[..., None], s_, r); c[..., 3] = (p >= PL[0]).astype(float); return c


def colour(p, sw):
    """RGBA: snow where most of the water falls as snow, rain otherwise; transparency grows with the amount."""
    frac = np.clip(np.where(p > 0.05, sw / np.maximum(p, 1e-6), 0), 0, 1); a = np.clip((np.log(np.maximum(p, 1e-3)) - np.log(0.3)) / (np.log(4) - np.log(0.3)), 0, 1) * 0.92
    r = RAIN(NORM(np.maximum(p, 0.5))); s = SNOW(NORM(np.maximum(p, 0.5))); w = np.clip((frac - 0.3) / 0.4, 0, 1)[..., None]
    c = r * (1 - w) + s * w; c[..., 3] = a; return c


BG = '#f2f4f7'


def _card(fig, x, y, w, h):
    from matplotlib.patches import FancyBboxPatch
    fig.patches.append(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.012', transform=fig.transFigure, fc='white', ec='#e1e6ec', lw=1.2, zorder=-10))


def _mapax(fig, rect, regs, ctry):
    ax = fig.add_axes(rect); ax.axis('off'); kx = np.cos(np.radians(41.5))
    for p_ in _paths(ctry):
        sh = MPath(p_.vertices + np.array([0.1, -0.1]), p_.codes); ax.add_patch(PathPatch(sh, fc='#dde3ea', ec='none', zorder=0.5))   # soft shadow
        ax.add_patch(PathPatch(p_, fc='#eef1f4', ec='none', zorder=1))
    clipP = PathPatch(MPath.make_compound_path(*_paths(ctry)), transform=ax.transData, fc='none', ec='none'); ax.add_patch(clipP)
    for r in regs:
        for p_ in _paths(r['geom']): ax.add_patch(PathPatch(p_, fc='none', ec=(1, 1, 1, 0.9), lw=1.1, zorder=3))
    for p_ in _paths(ctry): ax.add_patch(PathPatch(p_, fc='none', ec='#3c4a59', lw=1.5, zorder=4))
    bb = ctry.bounds; ax.set_xlim(bb[0] - 0.25, bb[2] + 1.3); ax.set_ylim(bb[1] - 0.3, bb[3] + 0.1); ax.set_aspect(1 / kx); return ax, clipP


def _hlegend(fig, rect, rows, edges, ext_lo=False, names=None):
    """horizontal legend: equal boxes = the very colours of the map, class edges written under the joints between the boxes"""
    lg = fig.add_axes(rect); lg.axis('off'); n = len(rows[0]); nr = len(rows); x0 = 0 if names is None else 1.6
    lg.set_xlim(0, x0 + n + 0.4); lg.set_ylim(-1.1, nr)
    for r_, cols in enumerate(rows):
        y = nr - 1 - r_
        for i_, col in enumerate(cols): lg.add_patch(Rectangle((x0 + i_ + 0.03, y + 0.06), 0.94, 0.88, fc=col, ec='none'))
        if names: lg.text(x0 - 0.15, y + 0.5, names[r_][0], ha='right', va='center', fontsize=11, fontweight='bold', color=names[r_][1])
    for i_, v in enumerate(edges): lg.text(x0 + i_ + (1 if ext_lo else 0), -0.12, v, ha='center', va='top', fontsize=10.5, color=BC['muted'])


def build(D, out, l, start=None, tshift=None):
    ok = ~np.isnan(np.array(D['p'], float)).all(axis=0); nv = int(np.nonzero(ok)[0].max()) + 1     # the run ends before the month does: keep the days with data
    if nv < len(D['days']):
        D = {k: (v[:nv] if k == 'days' else [r[:nv] for r in v] if k in ('p', 's', 'ps', 'pr', 't') else v) for k, v in D.items()}
        if tshift is not None: tshift = list(tshift)[:nv]
    T = TX[l]; days = [dt.date.fromisoformat(x) for x in D['days']]; P, SW, PS, la, lo, TG = grids(D)
    k0 = next((i for i, d in enumerate(days) if start and d >= dt.date.fromisoformat(start)), 0); days = days[k0:]; P, SW, PS, TG = P[k0:], SW[k0:], PS[k0:], TG[k0:]
    w = np.array(D['w_uz'], float); w = w / w.sum(); pts = D['points']; A = lambda key: np.array(D[key], float)[:, k0:]
    ser_p = list((A('p') * w[:, None]).sum(0)); ser_s = list((A('s') * w[:, None]).sum(0) / 0.7); ser_ps = list((A('ps') * w[:, None]).sum(0)); ser_pr = list((A('pr') * w[:, None]).sum(0))
    tsh = np.array(tshift if tshift is not None else [0.0] * len(D['days']), float)[k0:]
    TT = A('t') + tsh[None, :]; ser_t = list((TT * w[:, None]).sum(0)); TG = TG + tsh[:, None, None]
    PA = np.array(pts, float); cidx = [int(np.argmin((PA[:, 0] - c[3]) ** 2 + (PA[:, 1] - c[4]) ** 2)) for c in CITIES]
    up = lambda A_: np.clip(ndimage.zoom(A_, UP, order=3), 0, None); upt = lambda A_: ndimage.zoom(A_, UP, order=3)
    fig = VT.new_fig(); fig.set_facecolor(BG); VT.header(fig, T['t'], '', T['sub'].format(m=D.get('members', 51))); when = fig.texts[-2]
    regs = uz.load(); ctry = uz.country(regs)
    dl = (la[0] - la[1]) / 2; do = (lo[1] - lo[0]) / 2; ext_ = (lo[0] - do, lo[-1] + do, la[-1] - dl, la[0] + dl)
    # top: two map cards side by side — precipitation | temperature
    for x_ in (0.012, 0.506): _card(fig, x_, 0.335, 0.482, 0.555)
    axp, clp = _mapax(fig, [0.02, 0.44, 0.466, 0.41], regs, ctry)
    imp = axp.imshow(np.zeros((2, 2, 4)), extent=ext_, origin='upper', interpolation='nearest', zorder=2); imp.set_clip_path(clp)
    axt, clt = _mapax(fig, [0.514, 0.44, 0.466, 0.41], regs, ctry)
    imt = axt.imshow(np.zeros((2, 2)), extent=ext_, origin='upper', interpolation='nearest', cmap=TCM, norm=TN, zorder=2); imt.set_clip_path(clt)
    pe = [__import__('matplotlib.patheffects', fromlist=['x']).withStroke(linewidth=2.8, foreground='white')]; li = {'en': 0, 'uz': 1, 'ru': 2}[l]; ctext = []
    for c in CITIES:
        for ax_, keep in ((axp, False), (axt, True)):
            ax_.plot([c[4]], [c[3]], 'o', ms=4.5, mfc='#15202b', mec='white', mew=1.1, zorder=6)
            t_ = ax_.text(c[4] + 0.1, c[3] + 0.09, c[li], fontsize=10.5, fontweight='bold', color='#15202b', zorder=6, path_effects=pe)
            if keep: ctext.append(t_)
    fig.text(0.028, 0.865, T['mmd'] + ', ' + T['mm'] + '/' + T['day'], fontsize=15, fontweight='bold', color=BC['ink'], va='center'); fig.text(0.522, 0.865, T['tl'] + ', °C', fontsize=15, fontweight='bold', color=BC['ink'], va='center')
    _hlegend(fig, [0.03, 0.345, 0.45, 0.085], [RAIN_C, SNOW_C], [num(v, l, 1) if v < 1 else str(v) for v in PL], names=[(T['rain'], '#1f8a70'), (T['snow'], '#5536b8')])
    _hlegend(fig, [0.522, 0.35, 0.455, 0.05], [T_C], [(f"+{v}" if v > 0 else str(v).replace('-', '−')) for v in TL], ext_lo=True)
    # bottom: the day's numbers | the strip of days
    _card(fig, 0.012, 0.065, 0.3, 0.255); _card(fig, 0.322, 0.065, 0.666, 0.255)
    X = 0.03
    dbig = fig.text(X, 0.275, '', fontsize=30, fontweight='bold', color=BC['ink'], va='center'); dwd = fig.text(X + 0.18, 0.275, '', fontsize=15, color=BC['muted'], va='center')
    tb = fig.text(X, 0.215, '', fontsize=19, fontweight='bold', color=BC['ink'], va='center')
    sn = fig.text(X, 0.165, '', fontsize=16, fontweight='bold', color='#5536b8', va='center'); pr = fig.text(X, 0.12, '', fontsize=14, fontweight='bold', color='#1f8a70', va='center')
    fig.text(X, 0.085, T['avg'], fontsize=11.5, color=BC['muted'], va='center')
    st = fig.add_axes([0.36, 0.1, 0.585, 0.165]); st.set_facecolor('white'); x = np.arange(len(days)); rain_ = np.maximum(np.array(ser_p) - np.array(ser_s), 0)
    st.bar(x, rain_, color=RAIN_C[4], width=0.78); st.bar(x, ser_s, bottom=rain_, color=SNOW_C[4], width=0.78)
    tw = st.twinx(); tw.plot(x, ser_t, color='#d6452b', lw=2.4, marker='o', ms=3.5); tw.axhline(0, color='#d6452b', lw=0.8, ls=':', alpha=0.6)
    for sp_ in ('top', 'left', 'bottom'): tw.spines[sp_].set_visible(False)
    tw.spines['right'].set_color('#c9d1d9'); tw.tick_params(colors='#d6452b', labelsize=10, length=0)
    tmk, = tw.plot([0], [ser_t[0]], 'o', ms=9, mfc='#d6452b', mec='white', mew=1.5, zorder=5)
    for sp_ in ('top', 'right'): st.spines[sp_].set_visible(False)
    st.spines['left'].set_color('#c9d1d9'); st.spines['bottom'].set_color('#c9d1d9'); st.tick_params(colors=BC['muted'], labelsize=10, length=0)
    tk = [i for i, d in enumerate(days) if d.day in (1, 5, 10, 15, 20, 25, 30) or i == 0]; st.set_xticks(tk); st.set_xticklabels([str(days[i].day) for i in tk]); st.set_xlim(-0.7, len(days) - 0.3)
    fig.text(0.338, 0.29, T['strip'], fontsize=12.5, fontweight='bold', color=BC['ink'], va='center')
    cur = st.axvspan(-0.5, 0.5, color='#15202b', alpha=0.12, zorder=0)
    VT.source(fig)
    tmp = pathlib.Path(out).with_suffix(''); fr = tmp.parent / f'.mot_{tmp.name}'; fr.mkdir(parents=True, exist_ok=True); frames = []; n = 0
    c0 = fr / 'intro.png'; card(c0, l, f"{T['intro']} · {days[0].day} {MON[l][days[0].month - 1]} — {days[-1].day} {MON[l][days[-1].month - 1]}" if l != 'en' else f"{T['intro']} · {MON[l][days[0].month - 1]} {days[0].day} — {MON[l][days[-1].month - 1]} {days[-1].day}", f"ECMWF · {T['uz']}"); frames.append((c0, 2.0))
    fmt = lambda v: (num(v, l, 0, True) if round(v) != 0 else '0') + '°'
    def shot(i, f, sec):
        nonlocal n
        j = min(i + 1, len(days) - 1); pp = up(P[i] * (1 - f) + P[j] * f); ss = up(SW[i] * (1 - f) + SW[j] * f)
        imp.set_data(layer_p(pp, ss)); imt.set_data(upt(TG[i] * (1 - f) + TG[j] * f))
        k = i if f < 0.5 else j; d = days[k]
        dbig.set_text(f"{d.day} {MON[l][d.month - 1]}" if l != 'en' else f"{MON[l][d.month - 1]} {d.day}"); dwd.set_text(WD[l][d.weekday()]); when.set_text(f"{d.day:02d}.{d.month:02d}.{d.year}")
        for c, ttx, ci in zip(CITIES, ctext, cidx): ttx.set_text(f"{c[li]} {fmt(float(TT[ci, i] * (1 - f) + TT[ci, j] * f))}")
        tu = ser_t[i] * (1 - f) + ser_t[j] * f; tb.set_text(f"{T['tt']} {fmt(tu)}C"); tmk.set_data([i + f], [tu])
        sn.set_text(f"{T['ps'].capitalize()} {round(ser_ps[k] * 100)}%"); pr.set_text(f"{T['pr'].capitalize()} {round(ser_pr[k] * 100)}% · {num(ser_p[k], l, 1)} {T['mm']}")
        xk = i + f; cur.set_x(xk - 0.5)
        p = fr / f'{n:04d}.png'; n += 1; fig.savefig(p, dpi=VT.DPI, facecolor=BG); frames.append((p, sec))
    for i in range(len(days)):
        shot(i, 0.0, 0.7)
        if i < len(days) - 1:
            for f in (0.2, 0.4, 0.6, 0.8): shot(i, f, 0.1)
    frames[-1] = (frames[-1][0], 1.6)
    c1 = fr / 'end.png'; card(c1, l, T['t'], T['end'], k_end=True); frames.append((c1, 2.5))
    VT.export(frames, out); VT.plt.close(fig)
    for p in fr.iterdir(): p.unlink()
    fr.rmdir(); return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('daily'); ap.add_argument('out'); ap.add_argument('--lang', default='ru'); ap.add_argument('--from', dest='start'); a = ap.parse_args()
    print(build(json.loads(pathlib.Path(a.daily).read_text()), a.out, a.lang, a.start))
