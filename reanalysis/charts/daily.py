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
    from matplotlib.lines import Line2D; from matplotlib.patches import Patch
    WARM, COLD, NORM, INK, MUT, GRID = '#d6452b', '#2f74c0', '#55606d', BC['ink'], BC['muted'], '#e9edf1'
    t = np.array(series['t'], float); tn = np.array(series['tn'], float); tx = np.array(series['tx'], float); tnorm = st.get('t_norm')
    an = t - tnorm if tnorm is not None else np.zeros(n)
    L0, W0 = 0.06, 0.645
    def frame(a_, ticks=False):
        a_.set_xlim(-0.6, n - 0.4); [s_.set_visible(False) for s_ in a_.spines.values()]; a_.grid(axis='y', color=GRID, lw=1, zorder=0); a_.set_axisbelow(True)
        a_.tick_params(axis='y', labelsize=12, colors=MUT, length=0, pad=6)
        for i, d in enumerate(days):
            if d.weekday() == 0 and i: a_.axvline(i - 0.5, color='#dfe4ea', lw=1, zorder=0)
        if ticks:
            idx = [i for i, d in enumerate(days) if d.day == 1 or d.weekday() == 0 or i == n - 1]
            a_.set_xticks(idx); a_.set_xticklabels([f"{days[i].day}" for i in idx], fontsize=12.5, color=MUT); a_.tick_params(axis='x', length=0, pad=6)
        else: a_.set_xticks([])
    def head(y, txt, sub=''):
        fig.text(L0, y, txt, fontsize=15.5, fontweight='bold', color=INK, va='center')
        if sub: fig.text(L0 + 0.006 * len(txt) + 0.025, y, sub, fontsize=12, color=MUT, va='center')
    # A) daily mean temperature, min–max range and the normal
    ax = fig.add_axes([L0, 0.625, W0, 0.22]); frame(ax)
    ax.fill_between(x, tn, tx, color='#e8ecf1', lw=0, zorder=1)
    if tnorm is not None:
        xf = np.linspace(0, n - 1, (n - 1) * 20 + 1); tf = np.interp(xf, x, t)
        ax.fill_between(xf, tnorm, tf, where=tf >= tnorm, color=WARM, alpha=0.22, lw=0, zorder=2, interpolate=True)
        ax.fill_between(xf, tnorm, tf, where=tf < tnorm, color=COLD, alpha=0.22, lw=0, zorder=2, interpolate=True)
        ax.axhline(tnorm, color=NORM, lw=1.4, ls=(0, (5, 4)), zorder=3)
    ax.plot(x, t, color=INK, lw=2.4, zorder=5, solid_joinstyle='round', solid_capstyle='round')
    for key, col, dy in (('warmest', WARM, 1), ('coldest', COLD, -1)):
        w = st.get(key)
        if w and w.get('date') in series['days']:
            i = series['days'].index(w['date']); v = t[i]
            ax.scatter([i], [v], s=46, color=col, edgecolors='white', linewidths=1.5, zorder=7)
            ax.annotate(f"{num(w['value'], l)}°", (i, v), xytext=(0, 15 * dy), textcoords='offset points', ha='center', va='center', fontsize=12.5, fontweight='bold', color=col, zorder=8)
    ax.set_ylim(np.nanmin(tn) - 1, np.nanmax(tx) + 2)
    lg = {'ru': ('теплее нормы', 'холоднее нормы', 'норма', 'мин–макс за сутки', 'Отклонение от нормы по дням, °C'), 'uz': ('me’yordan iliq', 'me’yordan sovuq', 'me’yor', 'kunlik min–maks', 'Kunlik me’yordan farq, °C'),
          'en': ('warmer than normal', 'colder than normal', 'normal', 'daily min–max', 'Daily anomaly, °C')}[l]
    hs = [Patch(fc='#e8ecf1', label=lg[3]), Patch(fc=WARM, alpha=0.4, label=lg[0]), Patch(fc=COLD, alpha=0.4, label=lg[1])] + ([Line2D([], [], color=NORM, lw=1.4, ls=(0, (5, 4)), label=f"{lg[2]} {num(tnorm, l)} °C")] if tnorm is not None else [])
    head(0.885, f"{g('tmean', l)}, °C")
    fig.legend(handles=hs, loc='center right', bbox_to_anchor=(L0 + W0 + 0.004, 0.885), ncol=len(hs), frameon=False, fontsize=11.5, labelcolor=MUT, handlelength=1.5, columnspacing=1.2, handletextpad=0.5)
    # B) the daily anomaly as bars (the «stripes» of the month)
    bx = fig.add_axes([L0, 0.44, W0, 0.13]); frame(bx)
    bx.bar(x, an, color=[WARM if v >= 0 else COLD for v in an], width=0.74, zorder=3); bx.axhline(0, color=NORM, lw=1, zorder=4)
    m_ = max(1.0, np.nanmax(np.abs(an))) * 1.15; bx.set_ylim(-m_, m_); head(0.595, lg[4])
    # C) precipitation: daily bars, the running total against the running normal (right axis)
    cx = fig.add_axes([L0, 0.12, W0, 0.235]); frame(cx, True); p = np.nan_to_num(np.array(series['p'], float))
    cx.bar(x, p, color='#7fb3e6', width=0.74, zorder=3); cx.set_ylim(0, max(p.max() if n else 1, 0.5) * 1.3)
    rx = cx.twinx(); cum = np.cumsum(p); pn = st.get('p_norm')
    if pn is not None: rx.plot(x, pn * (x + 1) / n, color=NORM, lw=1.4, ls=(0, (5, 4)), zorder=5)
    rx.plot(x, cum, color='#0b4f8a', lw=2.6, zorder=6, solid_capstyle='round'); rx.scatter([n - 1], [cum[-1]], s=40, color='#0b4f8a', edgecolors='white', linewidths=1.4, zorder=7)
    rx.annotate(f"{num(cum[-1], l, 0)} {g('mm', l)}", (n - 1, cum[-1]), xytext=(-8, 12), textcoords='offset points', ha='right', fontsize=12.5, fontweight='bold', color='#0b4f8a')
    rx.set_ylim(0, max(cum.max() if n else 1, pn or 0, 1) * 1.2); [s_.set_visible(False) for s_ in rx.spines.values()]; rx.tick_params(axis='y', labelsize=12, colors='#0b4f8a', length=0)
    lc = {'ru': ('за сутки', 'накоплено', 'норма накопления'), 'uz': ('kunlik', 'jamlangan', 'me’yor bo‘yicha jamlanish'), 'en': ('daily', 'running total', 'normal running total')}[l]
    head(0.395, f"{g('precip_acc', l)}, {g('mm', l)}")
    hp = [Patch(fc='#7fb3e6', label=lc[0]), Line2D([], [], color='#0b4f8a', lw=2.6, label=lc[1])] + ([Line2D([], [], color=NORM, lw=1.4, ls=(0, (5, 4)), label=f"{lc[2]} ({num(pn, l, 0)} {g('mm', l)})")] if pn is not None else [])
    fig.legend(handles=hp, loc='center right', bbox_to_anchor=(L0 + W0 + 0.004, 0.395), ncol=len(hp), frameon=False, fontsize=11.5, labelcolor=MUT, handlelength=1.5, columnspacing=1.2, handletextpad=0.5)
    # the right column: two key cards, then the regions ranked (the country) or the details (one region)
    X0, X1 = 0.735, 0.975; ta = st.get('t_anom'); pp = st.get('p_pct')
    def card(y, h, k, v, pill=None, pc=None, sub=''):
        fig.add_artist(VT.plt.Rectangle((X0, y - h / 2), X1 - X0, h, transform=fig.transFigure, fc='#f4f6f9', ec='none', zorder=1))
        fig.add_artist(VT.plt.Rectangle((X0, y - h / 2), 0.004, h, transform=fig.transFigure, fc=pc or INK, ec='none', zorder=2))
        fig.text(X0 + 0.016, y + h * 0.22, k, fontsize=12, color=MUT, va='center', zorder=2); fig.text(X0 + 0.016, y - h * 0.16, v, fontsize=22, fontweight='bold', color=INK, va='center', zorder=2)
        if sub: fig.text(X1 - 0.012, y + h * 0.22, sub, fontsize=11, color=MUT, ha='right', va='center', zorder=2)
        if pill: fig.text(X1 - 0.012, y - h * 0.16, pill, fontsize=14, fontweight='bold', color='white', ha='right', va='center', zorder=3, bbox=dict(boxstyle='round,pad=0.35', fc=pc, ec='none'))
    nrm = {'ru': 'норма', 'uz': 'me’yor', 'en': 'normal'}[l]
    card(0.815, 0.095, g('tmean', l), f"{num(st.get('t_mean'), l)} °C", (num(ta, l, 1, True) + ' °C') if ta is not None else None, WARM if (ta or 0) >= 0 else COLD, f"{nrm} {num(tnorm, l)} °C")
    card(0.705, 0.095, g('precip_acc', l), f"{num(st.get('p_total'), l, 0)} {g('mm', l)}", (num(pp, l, 0) + ' %') if pp is not None else None, '#1f8a70' if (pp or 0) >= 100 else '#b5762c', f"{nrm} {num(st.get('p_norm'), l, 0)} {g('mm', l)}")
    reg = [r for r in (res.get('regions') or []) if r.get('t_anom') is not None]
    if len(reg) > 1:
        try:
            from reanalysis.texts.build import REG_ORDER_KEY as _rk
        except Exception: _rk = None
        reg = sorted(reg, key=lambda r: -r['t_anom'])
        hd = {'ru': ('По областям', 'аномалия, °C', 'осадки'), 'uz': ('Viloyatlar bo‘yicha', 'farq, °C', 'yog‘in'), 'en': ('By region', 'anomaly, °C', 'precip.')}[l]
        y0_ = 0.625; fig.text(X0, y0_, hd[0], fontsize=13.5, fontweight='bold', color=INK, va='center'); fig.text(X1 - 0.055, y0_, hd[1], fontsize=10.5, color=MUT, ha='right', va='center'); fig.text(X1, y0_, hd[2], fontsize=10.5, color=MUT, ha='right', va='center')
        rax = fig.add_axes([X0 + 0.085, 0.10, X1 - X0 - 0.15, 0.50]); rax.axis('off'); k_ = len(reg)
        mx_ = max(abs(r['t_anom']) for r in reg) or 1
        for j, r in enumerate(reg):
            yy = k_ - 1 - j; v = r['t_anom']; rax.barh(yy, v, color=WARM if v >= 0 else COLD, height=0.62, alpha=0.9)
            nm_ = {'Ташкент': 'г. Ташкент', 'Toshkent': 'Toshkent shahri', 'Tashkent': 'Tashkent city'}.get(r['name'][l], r['name'][l]).replace(' viloyati', '').replace(' обл.', '').replace(' Region', '').replace('Republic of ', '').replace(' Respublikasi', '')
            fig.text(X0, 0.10 + 0.50 * (yy + 0.5) / k_, nm_, fontsize=11, color=INK, va='center')
            rax.text(v + (0.03 if v >= 0 else -0.03) * mx_ * 2, yy, num(v, l, 1, True), fontsize=10.5, fontweight='bold', color=INK, va='center', ha='left' if v >= 0 else 'right')
            pv = r.get('p_pct'); fig.text(X1, 0.10 + 0.50 * (yy + 0.5) / k_, (num(pv, l, 0) + '%') if pv is not None else '—', fontsize=11, fontweight='bold', color='#1f8a70' if (pv or 0) >= 100 else '#b5762c', ha='right', va='center')
        rax.set_xlim(min(0, -mx_) * 1.35 if any(r['t_anom'] < 0 for r in reg) else 0, mx_ * 1.45); rax.set_ylim(-0.5, k_ - 0.5); rax.axvline(0, color=NORM, lw=0.8)
    else:
        rows = []
        if st.get('warmest'): rows += [(g('warmest', l), f"{fdate(st['warmest']['date'], l)} · {num(st['warmest']['value'], l)} °C"), (g('coldest', l), f"{fdate(st['coldest']['date'], l)} · {num(st['coldest']['value'], l)} °C")]
        wd = sum(1 for v in p if v >= S.WET_DAY_MM); rows.append(({'ru': 'Дней с осадками ≥1 мм', 'uz': 'Yog‘inli kunlar (≥1 mm)', 'en': 'Days with ≥1 mm'}[l], str(wd)))
        if tnorm is not None: rows.append(({'ru': 'Дней теплее нормы', 'uz': 'Me’yordan iliq kunlar', 'en': 'Days warmer than normal'}[l], f"{int((t >= tnorm).sum())} / {n}"))
        for i, (k, v) in enumerate(rows):
            y = 0.585 - i * 0.07; fig.text(X0 + 0.012, y, k, fontsize=12.5, color=MUT, va='center'); fig.text(X1 - 0.012, y, v, fontsize=15, fontweight='bold', color=INK, ha='right', va='center')
            fig.add_artist(VT.plt.Line2D([X0, X1], [y - 0.035, y - 0.035], transform=fig.transFigure, color=GRID, lw=1))
    if res.get('synthetic'): fig.text(0.5, 0.5, SYNTH[l], fontsize=44, fontweight='bold', color=BC['danger'], alpha=0.16, ha='center', va='center', rotation=18, zorder=40)
    VT.source(fig); fig.savefig(path, dpi=VT.DPI, facecolor='white'); VT.plt.close(fig); return path
