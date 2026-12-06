"""The daily chart: area-mean temperature per day against the monthly normal, and daily precipitation bars. Same frame as the «Осадки» video (tools/video_template.py)."""
import sys, pathlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'tools'))
import video_template as VT, video_config as VC
from video_config import BRAND_COLORS as BC
from reanalysis.config import settings as S
from reanalysis.texts.dictionary import g, SYNTH, MONTH
from reanalysis.texts.build import title, num, fdate


def chart(res, series, l, path):
    """series: {'days': [date…], 't': [...], 'tn': [...], 'tx': [...], 'p': [...]}  (area-means of the territory)."""
    fig = VT.new_fig(); P = res['period']; st = res['stats']
    VT.header(fig, title(res, l), f"{fdate(P['start'], l)} — {fdate(P['end'], l)}", f"{S.SOURCE_LABEL} · {g('normal', l)} {S.NORMAL_PERIOD[0]}–{S.NORMAL_PERIOD[1]} · {g('spatial', l)}")
    days = [__import__('datetime').date.fromisoformat(d) for d in series['days']]; x = np.arange(len(days)); n = len(days)
    WARM, COLD, NORM, INK, MUT = '#d6452b', '#2f74c0', '#41505f', BC['ink'], BC['muted']
    t = np.array(series['t'], float); tn = np.array(series['tn'], float); tx = np.array(series['tx'], float); tnorm = st.get('t_norm')
    # 1) temperature: the daily min–max range (light), the daily mean, the normal; warm days filled red above the normal, cold days blue below it
    ax = fig.add_axes([0.055, 0.50, 0.66, 0.35]); ax.set_facecolor('white')
    ax.fill_between(x, tn, tx, color='#e9edf2', lw=0, zorder=1, step=None)
    if tnorm is not None:
        xf = np.linspace(0, n - 1, (n - 1) * 20 + 1); tf = np.interp(xf, x, t)
        ax.fill_between(xf, tnorm, tf, where=tf >= tnorm, color=WARM, alpha=0.28, lw=0, zorder=2, interpolate=True)
        ax.fill_between(xf, tnorm, tf, where=tf < tnorm, color=COLD, alpha=0.28, lw=0, zorder=2, interpolate=True)
        ax.axhline(tnorm, color=NORM, lw=1.6, ls=(0, (6, 4)), zorder=3)
    ax.plot(x, t, color=INK, lw=2.6, zorder=5, solid_joinstyle='round')
    ax.scatter(x, t, s=22, c=[WARM if (tnorm is None or v >= tnorm) else COLD for v in t], edgecolors='white', linewidths=0.8, zorder=6)
    for key, col, dy in (('warmest', WARM, 1), ('coldest', COLD, -1)):
        w = st.get(key)
        if w and w.get('date') in series['days']:
            i = series['days'].index(w['date']); v = t[i]
            ax.scatter([i], [v], s=150, facecolors='none', edgecolors=col, linewidths=2.2, zorder=7)
            ax.annotate(f"{num(w['value'], l)} °C", (i, v), xytext=(0, 18 * dy), textcoords='offset points', ha='center', va='center', fontsize=12.5, fontweight='bold', color=col, zorder=8,
                        bbox=dict(boxstyle='round,pad=0.25', fc='white', ec=col, lw=1.2))
    ax.set_xlim(-0.6, n - 0.4); [s_.set_visible(False) for s_ in ax.spines.values()]; ax.grid(axis='y', color='#e6eaef', lw=1, zorder=0); ax.set_xticks([])
    ax.tick_params(axis='y', labelsize=13, colors=MUT, length=0); lo = np.nanmin(tn); hi = np.nanmax(tx); ax.set_ylim(lo - 1.5, hi + 2.5)
    fig.text(0.055, 0.885, f"{g('tmean', l)}, °C", fontsize=16, fontweight='bold', color=INK, va='center')
    lg = {'ru': ('теплее нормы', 'холоднее нормы', 'норма', 'мин–макс'), 'uz': ('me’yordan iliq', 'me’yordan sovuq', 'me’yor', 'min–maks'), 'en': ('warmer than normal', 'colder than normal', 'normal', 'min–max')}[l]
    from matplotlib.lines import Line2D; from matplotlib.patches import Patch
    hs = [Patch(fc='#e9edf2', label=lg[3]), Patch(fc=WARM, alpha=0.45, label=lg[0]), Patch(fc=COLD, alpha=0.45, label=lg[1])] + ([Line2D([], [], color=NORM, lw=1.6, ls=(0, (6, 4)), label=f"{lg[2]} {num(tnorm, l)} °C")] if tnorm is not None else [])
    fig.legend(handles=hs, loc='center right', bbox_to_anchor=(0.718, 0.885), ncol=len(hs), frameon=False, fontsize=12, labelcolor=MUT, handlelength=1.6, columnspacing=1.4)
    # 2) precipitation: the daily bars and, on the right axis, the running total against the running normal
    bx = fig.add_axes([0.055, 0.15, 0.66, 0.26]); p = np.nan_to_num(np.array(series['p'], float))
    bx.bar(x, p, color='#5aa0e0', width=0.7, zorder=3)
    bx.set_xlim(-0.6, n - 0.4); [s_.set_visible(False) for s_ in bx.spines.values()]; bx.grid(axis='y', color='#e6eaef', lw=1, zorder=0); bx.tick_params(axis='y', labelsize=12, colors=MUT, length=0)
    step = max(1, n // 16); bx.set_xticks(x[::step]); bx.set_xticklabels([str(d.day) for d in days[::step]], fontsize=13, color=MUT); bx.tick_params(axis='x', length=0)
    cx = bx.twinx(); cum = np.cumsum(p); cx.plot(x, cum, color='#0b4f8a', lw=2.6, zorder=6)
    pn = st.get('p_norm')
    if pn is not None: cx.plot(x, pn * (x + 1) / n, color=NORM, lw=1.6, ls=(0, (6, 4)), zorder=5)
    cx.set_ylim(0, max(cum.max() if len(cum) else 1, pn or 0, 1) * 1.15); [s_.set_visible(False) for s_ in cx.spines.values()]; cx.tick_params(axis='y', labelsize=12, colors='#0b4f8a', length=0)
    bx.set_ylim(0, max(p.max() if len(p) else 1, 0.5) * 1.25)
    fig.text(0.055, 0.44, f"{g('precip_acc', l)}, {g('mm', l)}", fontsize=16, fontweight='bold', color=INK, va='center')
    lc = {'ru': ('за день', 'накопленная сумма', 'норма за месяц'), 'uz': ('kunlik', 'jamlangan miqdor', 'oylik me’yor'), 'en': ('daily', 'running total', 'monthly normal')}[l]
    hp = [Patch(fc='#5aa0e0', label=lc[0]), Line2D([], [], color='#0b4f8a', lw=2.6, label=lc[1])] + ([Line2D([], [], color=NORM, lw=1.6, ls=(0, (6, 4)), label=f"{lc[2]} {num(pn, l, 0)} {g('mm', l)}")] if pn is not None else [])
    fig.legend(handles=hp, loc='center right', bbox_to_anchor=(0.718, 0.44), ncol=len(hp), frameon=False, fontsize=12, labelcolor=MUT, handlelength=1.6, columnspacing=1.4)
    # 3) the key figures: cards with the anomaly as a coloured pill
    X0, X1 = 0.745, 0.975; ta = st.get('t_anom'); pp = st.get('p_pct')
    def card(y, h, k, v, pill=None, pc=None):
        fig.add_artist(VT.plt.Rectangle((X0, y - h / 2), X1 - X0, h, transform=fig.transFigure, fc='#f5f7fa', ec='none', zorder=1))
        fig.text(X0 + 0.012, y + h * 0.18, k, fontsize=12.5, color=MUT, va='center', zorder=2); fig.text(X0 + 0.012, y - h * 0.2, v, fontsize=21, fontweight='bold', color=INK, va='center', zorder=2)
        if pill: fig.text(X1 - 0.012, y - h * 0.2, pill, fontsize=14, fontweight='bold', color='white', ha='right', va='center', zorder=3, bbox=dict(boxstyle='round,pad=0.35', fc=pc, ec='none'))
    card(0.80, 0.105, g('tmean', l), f"{num(st.get('t_mean'), l)} °C", (num(ta, l, 1, True) + ' °C') if ta is not None else None, WARM if (ta or 0) >= 0 else COLD)
    card(0.68, 0.105, g('precip_acc', l), f"{num(st.get('p_total'), l, 0)} {g('mm', l)}", (num(pp, l, 0) + ' %') if pp is not None else None, '#1f8a70' if (pp or 0) >= 100 else '#b5762c')
    rows = [(g('normal', l) + ' (°C)', f"{num(tnorm, l)} °C"), (g('normal', l) + ', ' + g('mm', l), num(st.get('p_norm'), l, 0))]
    if st.get('warmest'): rows += [(g('warmest', l), f"{fdate(st['warmest']['date'], l)} · {num(st['warmest']['value'], l)} °C"), (g('coldest', l), f"{fdate(st['coldest']['date'], l)} · {num(st['coldest']['value'], l)} °C")]
    wd = sum(1 for v in p if v >= S.WET_DAY_MM); rows.append(({'ru': 'Дней с осадками ≥1 мм', 'uz': 'Yog‘inli kunlar (≥1 mm)', 'en': 'Days with ≥1 mm'}[l], str(wd)))
    if tnorm is not None: rows.append(({'ru': 'Дней теплее нормы', 'uz': 'Me’yordan iliq kunlar', 'en': 'Days warmer than normal'}[l], f"{int((t >= tnorm).sum())} / {n}"))
    for i, (k, v) in enumerate(rows):
        y = 0.575 - i * 0.062; fig.text(X0 + 0.012, y, k, fontsize=12.5, color=MUT, va='center'); fig.text(X1 - 0.012, y, v, fontsize=15, fontweight='bold', color=INK, ha='right', va='center')
        fig.add_artist(VT.plt.Line2D([X0, X1], [y - 0.031, y - 0.031], transform=fig.transFigure, color='#e6eaef', lw=1))
    if res.get('synthetic'): fig.text(0.5, 0.5, SYNTH[l], fontsize=44, fontweight='bold', color=BC['danger'], alpha=0.16, ha='center', va='center', rotation=18, zorder=40)
    VT.source(fig); fig.savefig(path, dpi=VT.DPI, facecolor='white'); VT.plt.close(fig); return path
