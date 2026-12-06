"""Decade forecast as a map of the regions (temperature anomaly, precipitation % of normal) and a short Full HD video of it.
python -m forecast.fmap FC.json OUTDIR [--decade 1] [--langs ru,uz,en] [--prefix ec46] [--video]
Writes {prefix}_d{N}_map_t_{l}.png, {prefix}_d{N}_map_p_{l}.png and, with --video, {prefix}_d{N}_{l}.mp4."""
import sys, json, argparse, pathlib, datetime as dt
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
import video_template as VT
from video_config import BRAND_COLORS as BC
import matplotlib
matplotlib.rcParams['hatch.color'] = 'white'; matplotlib.rcParams['hatch.linewidth'] = 1.6
import matplotlib.cm as cm, matplotlib.colors as mc
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as MPath
from reanalysis.boundaries import uz
from reanalysis.maps.choropleth import LABEL_AT
from reanalysis.texts.build import num
from forecast.comment import comment

ORDER = ['R13', 'R8', 'R9', 'R10', 'R7', 'R2', 'R1', 'R0', 'R12', 'R6', 'R11', 'R5', 'R4', 'R3']
MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
TX = {
    'ru': dict(t='Прогноз: отклонение температуры', p='Прогноз: осадки, % нормы', warm='теплее нормы', cold='холоднее нормы', near='около нормы', wet='больше нормы', dry='меньше нормы',
               nosig='нет явного сигнала', prob='вероятность', uz='Узбекистан', hatch='штриховка — нет явного сигнала', rel=('надёжность низкая', 'надёжность средняя', 'надёжность хорошая'),
               norm='норма', anom='отклонение от нормы 1991–2020', pct='% = прогноз ÷ норма × 100', snow='вероятность снега', days='дн.', s='Прогноз: снег и дождь', sn='снег', rn='дождь', snowp='вероятность снега', cm='см', mm='мм', ofn='нормы', intro='Прогноз по декадам', end='Ансамблевый прогноз: вероятности, а не гарантия',
               cat=('ниже нормы', 'около нормы', 'выше нормы')),
    'uz': dict(t='Prognoz: harorat og‘ishi', p='Prognoz: yog‘in, me’yorga nisbatan %', warm='me’yordan iliq', cold='me’yordan sovuq', near='me’yor atrofida', wet='me’yordan ko‘p', dry='me’yordan kam',
               nosig='aniq signal yo‘q', prob='ehtimol', uz='O‘zbekiston', hatch='shtrix — aniq signal yo‘q', rel=('ishonchlilik past', 'ishonchlilik o‘rtacha', 'ishonchlilik yaxshi'),
               norm='me’yor', anom='1991–2020 me’yoridan og‘ish', pct='% = prognoz ÷ me’yor × 100', snow='qor ehtimoli', days='kun', s='Prognoz: qor va yomg‘ir', sn='qor', rn='yomg‘ir', snowp='qor ehtimoli', cm='sm', mm='mm', ofn='me’yordan', intro='O‘n kunlik prognoz', end='Ansambl prognozi: ehtimollar, kafolat emas',
               cat=('me’yordan past', 'me’yor atrofida', 'me’yordan yuqori')),
    'en': dict(t='Forecast: temperature anomaly', p='Forecast: precipitation, % of normal', warm='warmer than normal', cold='colder than normal', near='near normal', wet='wetter than normal', dry='drier than normal',
               nosig='no clear signal', prob='probability', uz='Uzbekistan', hatch='hatching — no clear signal', rel=('low reliability', 'moderate reliability', 'good reliability'),
               norm='normal', anom='anomaly vs 1991–2020 normal', pct='% = forecast ÷ normal × 100', snow='chance of snow', days='days', s='Forecast: snow and rain', sn='snow', rn='rain', snowp='chance of snow', cm='cm', mm='mm', ofn='of normal', intro='Forecast by decades', end='Ensemble forecast: probabilities, not a guarantee',
               cat=('below normal', 'near normal', 'above normal')),
}


def rain(d):
    """liquid part of the median precipitation, mm (snow water ≈ cm of snow ÷ 0.7 ÷ 10 × 10 = cm ÷ 0.7 mm)"""
    return max((d.get('p_med') or 0) - (d.get('snow_cm') or 0) / 0.7, 0)


def period(dec, l):
    a, b = dt.date.fromisoformat(dec['start']), dt.date.fromisoformat(dec['end'])
    if l == 'en': return f"{MON[l][a.month - 1]} {a.day}–{b.day}, {a.year}"
    if l == 'uz': return f"{a.year}-yil {a.day}–{b.day}-{MON[l][a.month - 1]}"
    return f"{a.day}–{b.day} {MON[l][a.month - 1]} {a.year}"


def short(t, l):
    n = t['name'][l]
    if t['id'] == 'R8' and l == 'uz': return 'Toshkent vil.'
    if t['id'] == 'R13': return {'ru': 'г. Ташкент', 'uz': 'Toshkent sh.', 'en': 'Tashkent city'}[l]
    return n.replace(' viloyati', '').replace(' обл.', '').replace(' Region', '').replace('Республика ', '').replace('Respublikasi', '').strip()


def _paths(geom):
    out = []
    for pg in (list(geom.geoms) if geom.geom_type == 'MultiPolygon' else [geom]):
        v, c = [], []
        for ring in [pg.exterior] + list(pg.interiors):
            a = np.asarray(ring.coords); v += list(a); c += [MPath.MOVETO] + [MPath.LINETO] * (len(a) - 2) + [MPath.CLOSEPOLY]
        out.append(MPath(v, c))
    return out


class Scene:
    """One figure built once; frames change only colours, alphas and texts."""
    def __init__(self, fc, k, l):
        self.l = l; T = TX[l]; dec = fc['decades'][k]; M = fc['meta']
        terr = {t['id']: t for t in fc['territories']}; self.U = terr['UZ']['decades'][k]
        self.R = {rid: terr[rid]['decades'][k] for rid in ORDER if rid in terr and terr[rid]['decades'][k]}
        geoms = {f"R{r['id']}": r['geom'] for r in uz.load()}
        m = float(np.ceil(max([abs(d['t_anom']) for d in self.R.values()] + [2.0])))
        self.nt, self.ct = mc.Normalize(-m, m), matplotlib.colormaps['RdBu_r']
        self.np_, self.cp = mc.TwoSlopeNorm(vmin=0, vcenter=100, vmax=200), matplotlib.colormaps['BrBG']
        self.ns, self.cs = mc.Normalize(0, 100), mc.LinearSegmentedColormap.from_list('snow', ['#f3efe4', '#cfe3f2', '#7fb3dc', '#3b78b8', '#1d3f73'])
        fig = self.fig = VT.new_fig()
        self.hdr_args = (period(dec, l), f"ECMWF {M['model'].replace('ECMWF ', '').split(' (')[0]} · {M['members']} · {T['norm']} {M.get('normal', 'ERA5-Land 1991–2020')}")
        VT.header(fig, '', *self.hdr_args); self.title = fig.texts[-3]
        ax = self.ax = fig.add_axes([0.01, 0.06, 0.66, 0.84]); ax.axis('off')
        self.patch, self.hatch, self.lab = {}, {}, {}; xs, ys = [], []
        kx = np.cos(np.radians(41.5))
        for rid in ORDER:
            if rid not in self.R: continue
            g = geoms[rid]; self.patch[rid] = []; self.hatch[rid] = []
            for p in _paths(g):
                self.patch[rid].append(ax.add_patch(PathPatch(p, fc='#e9edf1', ec='white', lw=1.6, zorder=2)))
                self.hatch[rid].append(ax.add_patch(PathPatch(p, fc='none', ec='white', lw=0, hatch='///', zorder=3, visible=False)))
            b = g.bounds; xs += [b[0], b[2]]; ys += [b[1], b[3]]
            c = g.representative_point(); tx, ty = LABEL_AT.get(rid, (c.x, c.y)); xs.append(tx); ys.append(ty)
            ax.plot([c.x], [c.y], 'o', ms=5, mfc='#15202b', mec='white', mew=1.2, zorder=6)
            self.lab[rid] = ax.annotate('', xy=(c.x, c.y), xytext=(tx, ty), ha='center', va='center', fontsize=12.5, fontweight='bold', color='#15202b', zorder=7, annotation_clip=False,
                                        bbox=dict(boxstyle='round,pad=0.32', fc='white', ec='#cfd6dd', lw=2.2), arrowprops=dict(arrowstyle='-', color='#15202b', alpha=0.6, lw=1.0, shrinkB=2))
        ax.set_xlim(min(xs) - 1.6, max(xs) + 1.6); ax.set_ylim(min(ys) - 0.4, max(ys) + 0.4); ax.set_aspect(1 / kx)
        # right panel: the country's numbers, the scale, the notes
        X = 0.70
        self.big = fig.text(X, 0.79, '', fontsize=58, fontweight='bold', color=BC['ink'], va='center')
        self.l1 = fig.text(X, 0.705, '', fontsize=19, fontweight='bold', color=BC['ink'], va='center')
        self.l2 = fig.text(X, 0.66, '', fontsize=15, color=BC['muted'], va='center')
        fig.text(X, 0.86, T['uz'], fontsize=17, fontweight='bold', color=BC['muted'], va='center')
        r_ = self.U.get('skill_t_r')
        if r_ is not None:
            lvl = 0 if r_ < 0.3 else 1 if r_ < 0.5 else 2
            fig.text(X, 0.555, f" {T['rel'][lvl]} · r={num(r_, l, 2)} ", fontsize=13, color='white', va='center', bbox=dict(boxstyle='round,pad=0.3', fc=('#b5762c', '#5b6675', '#1f8a70')[lvl], ec='none'))
        sp = self.U.get('snow_prob')
        self.snowline = None
        if sp is not None: self.snowline = fig.text(X, 0.61, f"{T['snow'].capitalize()}: {round(sp * 100)}%" + (f" · ~{max(1, round(self.U.get('snow_days') or 0))} {T['days']}" if sp >= 0.4 else ''), fontsize=15, fontweight='bold', color='#2f74c0', va='center')
        self.cax = fig.add_axes([X, 0.42, 0.26, 0.035]); self.unit = fig.text(X, 0.495, '', fontsize=14, fontweight='bold', color=BC['ink'], va='center')
        self.note = fig.text(X, 0.37, '', fontsize=12, color=BC['muted'], va='top')
        self.hl = fig.text(X, 0.30, T['hatch'], fontsize=12, color=BC['muted'], va='center')
        self.hr = Rectangle((X, 0.285), 0.02, 0.03, transform=fig.transFigure, fc='#9aa5b1', ec='white', hatch='///', zorder=1); fig.patches.append(self.hr)
        self.hl.set_x(X + 0.027)
        VT.source(fig); self.mode = None

    def colour(self, rid, mode):
        d = self.R[rid]
        if mode == 's': return np.array(self.cs(self.ns((d.get('snow_prob') or 0) * 100)))
        return np.array(self.ct(self.nt(d['t_anom'])) if mode == 't' else self.cp(self.np_(min(d['p_pct'], 200))))

    def text(self, rid, mode):
        d = self.R[rid]; T = TX[self.l]; nm = short({'id': rid, 'name': self._names[rid]}, self.l)
        if mode == 's': return f"{nm}\n{T['sn']} {round((d.get('snow_prob') or 0) * 100)}% · {T['rn']} {num(rain(d), self.l, 0)} {T['mm']}"
        return f"{nm}  " + (f"{num(d['t_anom'], self.l, 1, True)}°" if mode == 't' else f"{num(d['p_pct'], self.l, 0)}%")

    def set_mode(self, mode):
        if mode == self.mode: return
        self.mode = mode; T = TX[self.l]; U = self.U; l = self.l
        for h_ in (self.snowline, self.hl, self.hr):
            if h_ is not None: h_.set_visible(mode != 's')
        self.title.set_text(T[mode])
        self.cax.clear(); n, c = {'t': (self.nt, self.ct), 'p': (self.np_, self.cp), 's': (self.ns, self.cs)}[mode]
        cb = self.fig.colorbar(cm.ScalarMappable(norm=n, cmap=c), cax=self.cax, orientation='horizontal'); cb.outline.set_visible(False); cb.ax.tick_params(labelsize=12, colors=BC['muted'], length=0)
        if mode == 't':
            self.unit.set_text('°C'); self.note.set_text(T['anom'])
            self.big.set_text(f"{num(U['t_anom'], l, 1, True)} °C"); self.big.set_color(BC['ink'] if U['sig_t'] is None else ('#c0392b' if U['t_anom'] >= 0 else '#1f5fa8'))
            i = int(np.argmax(U['prob_t'])); s = U['sig_t']
            self.l1.set_text(({'above': T['warm'], 'below': T['cold'], 'normal': T['near']}.get(s) or T['nosig']) + (f" · {round(U['prob_t'][i] * 100)}%" if s else ''))
            self.l2.set_text(f"{num(U['t_med'], l, 1)} °C · {T['norm']} {num(U['t_norm'], l, 1)} °C")
        elif mode == 's':
            sp = U.get('snow_prob') or 0; self.unit.set_text(f"% · {T['snowp']}"); self.note.set_text('')
            self.big.set_text(f"{round(sp * 100)} %"); self.big.set_color('#2f74c0' if sp >= 0.4 else BC['ink'])
            self.l1.set_text(T['snowp'] + (f" · ~{max(1, round(U.get('snow_days') or 0))} {T['days']}" if sp >= 0.15 else ''))
            self.l2.set_text(f"{T['rn']} ~{num(rain(U), l, 0)} {T['mm']} · {T['sn']} ~{num(U.get('snow_cm') or 0, l, 0)} {T['cm']}")
        else:
            self.unit.set_text('%'); self.note.set_text(T['pct'])
            self.big.set_text(f"{num(U['p_pct'], l, 0)} %"); s = U['sig_p']; self.big.set_color(BC['ink'] if s is None else ('#1f8a70' if s == 'above' else '#a0522d'))
            i = int(np.argmax(U['prob_p']))
            self.l1.set_text(({'above': T['wet'], 'below': T['dry'], 'normal': T['near']}.get(s) or T['nosig']) + (f" · {round(U['prob_p'][i] * 100)}%" if s else ''))
            self.l2.set_text(f"{num(U['p_med'], l, 0)} {T['mm']} · {T['norm']} {num(U['p_norm'], l, 0)} {T['mm']}")

    def draw(self, mode, fill=None, mix=0.0, path=None, other=None):
        """fill: {rid: 0..1} how far each region has appeared; mix: 0 → the mode's colours, 1 → the other mode's (crossfade)."""
        other = other or ('p' if mode == 't' else 't'); self.set_mode(mode if mix < 0.5 else other); grey = np.array(mc.to_rgba('#e9edf1'))
        for rid in self.patch:
            a = 1.0 if fill is None else fill.get(rid, 0.0)
            col = grey + (self.colour(rid, mode) * (1 - mix) + self.colour(rid, other) * mix - grey) * a
            for p in self.patch[rid]: p.set_facecolor(col)
            cur = self.mode; sig = True if cur == 's' else self.R[rid]['sig_t' if cur == 't' else 'sig_p']
            for h in self.hatch[rid]: h.set_visible(not sig and a > 0.6 and abs(mix - 0.5) > 0.3)
            L = self.lab[rid]; L.set_text(self.text(rid, cur)); L.set_alpha(a); L.get_bbox_patch().set_alpha(a); L.get_bbox_patch().set_edgecolor(col); L.arrow_patch.set_alpha(0.6 * a)
        if path: self.fig.savefig(path, dpi=VT.DPI, facecolor='white')


def card(path, l, title, sub, k_end=False):
    fig = VT.new_fig(); VT.header(fig, TX[l]['intro'], '', '')
    (VT.end if k_end else (lambda f, a, b: VT.intro(f, 1.0, a, b)))(fig, title, sub); VT.source(fig)
    fig.savefig(path, dpi=VT.DPI, facecolor='white'); VT.plt.close(fig)


def build(fc, out, k, langs, prefix, video):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); res = []
    for l in langs:
        S = Scene(fc, k, l); S._names = {t['id']: t['name'] for t in fc['territories']}
        modes = ('t', 'p', 's') if S.U.get('snow_prob') is not None else ('t', 'p')
        for mode in modes:
            p = out / f"{prefix}_d{k + 1}_map_{mode}_{l}.png"; S.draw(mode, path=p); res.append(p)
        if not video: VT.plt.close(S.fig); continue
        fr = out / f'.fr_{l}'; fr.mkdir(exist_ok=True); frames = []; n = 0
        def shot(sec, **kw):
            nonlocal n; p = fr / f'{n:04d}.png'; n += 1; S.draw(path=p, **kw); frames.append((p, sec))
        dec = fc['decades'][k]; T = TX[l]; dt_ = 1 / 30
        c0 = fr / 'intro.png'; card(c0, l, f"{T['intro']} · {period(dec, l)}", f"ECMWF · {T['uz']}"); frames.append((c0, 2.2))
        ids = list(S.patch); step, ramp = 3, 8; total = (len(ids) - 1) * step + ramp
        for f in range(0, total + 1, 2):
            shot(2 * dt_, mode='t', fill={rid: min(max((f - i * step) / ramp, 0), 1) for i, rid in enumerate(ids)})
        shot(4.5, mode='t')
        for f in range(1, 21): shot(dt_ * 1.5, mode='t', mix=f / 20)
        shot(4.5, mode='p')
        if 's' in modes:
            for f in range(1, 21): shot(dt_ * 1.5, mode='p', other='s', mix=f / 20)
            shot(4.5, mode='s')
        U = S.U; tl = ({'above': T['warm'], 'below': T['cold']}.get(U['sig_t']) or T['nosig'])
        c1 = fr / 'end.png'; card(c1, l, f"{num(U['t_anom'], l, 1, True)} °C · {tl}  |  {num(U['p_pct'], l, 0)} % {T['ofn']}", comment(U, l, True) if U.get('snow_prob') is not None else f"{T['end']} · @ObHavo_ECMWF_bot", k_end=True); frames.append((c1, 3.0))
        v = out / f"{prefix}_d{k + 1}_{l}.mp4"; VT.export(frames, v); res.append(v); VT.plt.close(S.fig)
        for p in fr.iterdir(): p.unlink()
        fr.rmdir()
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('fc'); ap.add_argument('out'); ap.add_argument('--decade', type=int, default=0); ap.add_argument('--langs', default='ru,uz,en')
    ap.add_argument('--prefix', default='fc'); ap.add_argument('--video', action='store_true'); a = ap.parse_args()
    fc = json.load(open(a.fc)); ks = [a.decade - 1] if a.decade else [i for i, d in enumerate(fc['territories'][0]['decades']) if d]
    for k in ks: print(*build(fc, a.out, k, a.langs.split(','), a.prefix, a.video), sep='\n')
