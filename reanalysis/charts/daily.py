"""The daily chart: area-mean temperature per day against the monthly normal, and daily precipitation bars. Same frame as the «Осадки» video (tools/video_template.py)."""
import sys, pathlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'tools'))
import video_template as VT, video_config as VC
from video_config import BRAND_COLORS as BC
from reanalysis.config import settings as S
from reanalysis.texts.dictionary import g, SYNTH, MONTH
from reanalysis.texts.build import title, num, fdate


REG_ORDER = [r'tashkent city|toshkent shahri|^tashkent$|^toshkent$|^ташкент$', r'tashkent|toshkent|ташкент', r'syrdarya|sirdaryo|сырдар', r'jizza|джизак', r'samar|самарканд', r'fergana|farg|ферган',
             r'namangan|наманган', r'andij|андижан', r'kashka|qashqa|кашкадар', r'surkh|surxon|сурхандар', r'bukh|buxor|бухар', r'navo|навои', r'khorez|xorazm|хорезм', r'karakalp|qoraqalp|каракалп']


def _rank(r):
    import re
    ns = [str(v).lower() for v in r['name'].values()]
    for i, pat in enumerate(REG_ORDER):
        if any(re.search(pat, n) for n in ns): return i
    return 99


def _short(r, l):
    n = r['name'][l]
    if n in ('Ташкент', 'Toshkent', 'Tashkent'): return {'ru': 'г. Ташкент', 'uz': 'Toshkent sh.', 'en': 'Tashkent city'}[l]
    if n in ('Ташкентская обл.', 'Toshkent viloyati', 'Tashkent Region'): return {'ru': 'Ташкентская обл.', 'uz': 'Toshkent vil.', 'en': 'Tashkent Reg.'}[l]
    return n.replace(' viloyati', '').replace(' обл.', '').replace(' Region', '').replace('Republic of ', '').replace(' Respublikasi', '').replace('Республика ', '')


TX = {
    'ru': dict(h='Климатические итоги {m}', sub='{c} · {y}', per='{a} — {b} · реанализ ERA5-Land · норма 1991–2020', tcard='Средняя температура', pcard='Осадки за месяц', norm='норма', dev='отклонение',
               t='Среднесуточная температура, °C', tn='норма для дня', band='диапазон: средние по территории суточные мин. и макс.', warm='теплее нормы', cold='холоднее нормы',
               an='Суточная аномалия температуры, °C (факт − норма для дня)', pd='Осадки за сутки, мм', pc='Накопленные осадки, мм', pcn='норма накопления', reg='По регионам', ta='аномалия, °C', pp='осадки, % нормы',
               test='ТЕСТОВЫЕ ДАННЫЕ', foot='Источник: реанализ ERA5-Land (C3S/ECMWF). Норма: 1991–2020. Метод: средневзвешенное по площади ячеек (доля ячейки × cos широты) внутри границ территории, одинаково для факта и нормы; сутки — по Asia/Tashkent. Суточная норма температуры — интерполяция месячных норм с сохранением среднего; суточная норма осадков — месячная норма, поровну по дням.'),
    'uz': dict(h='{m} iqlim yakunlari', sub='{c} · {y}', per='{a} — {b} · ERA5-Land reanalizi · me’yor 1991–2020', tcard='O‘rtacha harorat', pcard='Oylik yog‘in', norm='me’yor', dev='farq',
               t='O‘rtacha sutkalik harorat, °C', tn='kun me’yori', band='hudud bo‘yicha o‘rtacha sutkalik min. va maks.', warm='me’yordan iliq', cold='me’yordan sovuq',
               an='Sutkalik harorat anomaliyasi, °C (fakt − kun me’yori)', pd='Sutkalik yog‘in, mm', pc='Jamlangan yog‘in, mm', pcn='me’yor bo‘yicha jamlanish', reg='Hududlar bo‘yicha', ta='farq, °C', pp='yog‘in, % me’yor',
               test='SINOV MA’LUMOTLARI', foot='Manba: ERA5-Land reanalizi (C3S/ECMWF). Me’yor: 1991–2020. Usul: hudud chegaralari ichida katak maydoni bo‘yicha o‘rtacha (katak ulushi × cos kenglik), fakt va me’yor uchun bir xil; sutka — Asia/Tashkent. Kunlik harorat me’yori — oylik me’yorlar interpolyatsiyasi (o‘rtacha saqlanadi); kunlik yog‘in me’yori — oylik me’yor kunlarga teng bo‘lingan.'),
    'en': dict(h='Climate summary of {m}', sub='{c} · {y}', per='{a} — {b} · ERA5-Land reanalysis · normal 1991–2020', tcard='Mean temperature', pcard='Monthly precipitation', norm='normal', dev='anomaly',
               t='Daily mean temperature, °C', tn='normal for the day', band='range: area-mean daily min and max', warm='warmer than normal', cold='colder than normal',
               an='Daily temperature anomaly, °C (actual − daily normal)', pd='Daily precipitation, mm', pc='Running total, mm', pcn='normal running total', reg='By region', ta='anomaly, °C', pp='precip., % of normal',
               test='TEST DATA', foot='Source: ERA5-Land reanalysis (C3S/ECMWF). Normal: 1991–2020. Method: area-weighted mean of grid cells (cell share × cos latitude) within the territory borders, the same for actual and normal; days on Asia/Tashkent time. Daily temperature normal: mean-preserving interpolation of monthly normals; daily precipitation normal: monthly normal spread evenly over the days.')}


def chart(res, series, l, path, svg=None):
    """The monthly bulletin (16:9): two key cards, then temperature, its daily anomaly, daily and accumulated precipitation on one date axis; the regions on the right."""
    import datetime as _dt
    from matplotlib.lines import Line2D; from matplotlib.patches import Patch, FancyBboxPatch
    X = TX[l]; P = res['period']; st = res['stats']; fig = VT.new_fig(); fig.patch.set_facecolor('#f7f8fa')
    WARM, COLD, NORM, INK, MUT, GRID, RAIN, CUM, DRY, WET = '#d6452b', '#2f74c0', '#4a5563', '#15202b', '#5b6675', '#e3e7ec', '#7fb3e6', '#0b4f8a', '#b5762c', '#1f8a70'
    days = [_dt.date.fromisoformat(d) for d in series['days']]; n = len(days); x = np.arange(n)
    t = np.array(series['t'], float); tn = np.array(series['tn'], float); tx = np.array(series['tx'], float); p = np.nan_to_num(np.array(series['p'], float))
    tnd = np.array([v if v is not None else np.nan for v in series.get('tnorm', [None] * n)], float); pnd = np.array([v if v is not None else np.nan for v in series.get('pnorm', [None] * n)], float)
    if not np.isfinite(tnd).any() and st.get('t_norm') is not None: tnd = np.full(n, st['t_norm'])
    an = t - tnd; ta, pp, tnorm, pnorm = st.get('t_anom'), st.get('p_pct'), st.get('t_norm'), st.get('p_norm')
    # header: «Climate summary of October» · «Uzbekistan · 2026», period and source on the right, the test badge
    mname = MONTH['ru'][P['month'] - 1] if l == 'ru' else MONTH[l][P['month'] - 1]
    h = X['h'].format(m=mname); h = h[0].upper() + h[1:]
    VT.header(fig, h, X['sub'].format(c=res['territory']['name'][l], y=P['year']), X['per'].format(a=fdate(P['start'], l), b=fdate(P['end'], l)))
    if res.get('synthetic'): fig.text(0.125 + 0.0098 * len(h), 0.952, X['test'], fontsize=11.5, fontweight='bold', color='white', va='center', zorder=20, bbox=dict(boxstyle='round,pad=0.35', fc=BC['danger'], ec='none'))
    # the two key cards
    def card(x0, w, k, fact, nrm, dv, col):
        y0, hh = 0.775, 0.105
        fig.patches.append(FancyBboxPatch((x0, y0), w, hh, boxstyle='round,pad=0,rounding_size=0.008', transform=fig.transFigure, fc='white', ec='#e1e5ea', lw=1, zorder=1))
        fig.patches.append(VT.Rectangle((x0, y0 + 0.012), 0.004, hh - 0.024, transform=fig.transFigure, fc=col, ec='none', zorder=2))
        fig.text(x0 + 0.018, y0 + hh - 0.024, k, fontsize=13, color=MUT, va='center', zorder=3)
        fig.text(x0 + 0.018, y0 + 0.037, fact, fontsize=30, fontweight='bold', color=INK, va='center', zorder=3)
        fig.text(x0 + w - 0.016, y0 + hh - 0.024, f"{X['norm']} {nrm}", fontsize=12.5, color=MUT, ha='right', va='center', zorder=3)
        if dv: fig.text(x0 + w - 0.016, y0 + 0.037, dv, fontsize=17, fontweight='bold', color='white', ha='right', va='center', zorder=3, bbox=dict(boxstyle='round,pad=0.38', fc=col, ec='none'))
    card(0.035, 0.31, X['tcard'], f"{num(st.get('t_mean'), l)} °C", f"{num(tnorm, l)} °C", (num(ta, l, 1, True) + ' °C') if ta is not None else None, WARM if (ta or 0) >= 0 else COLD)
    pdv = (num(pp, l, 0) + ' %') if pp is not None else ((num(st.get('p_dev'), l, 0, True) + ' ' + g('mm', l)) if st.get('p_dev') is not None else '—')
    card(0.36, 0.31, X['pcard'], f"{num(st.get('p_total'), l, 0)} {g('mm', l)}", f"{num(pnorm, l, 0)} {g('mm', l)}", pdv, WET if (pp or 0) >= 100 else DRY)
    # the four panels on one date axis
    L0, W0 = 0.06, 0.625
    def frame(a_, ticks=False):
        a_.set_facecolor('white'); a_.set_xlim(-0.6, n - 0.4); [s_.set_visible(False) for s_ in a_.spines.values()]; a_.grid(axis='y', color=GRID, lw=0.9, zorder=0); a_.set_axisbelow(True)
        a_.tick_params(axis='y', labelsize=12, colors=MUT, length=0, pad=5)
        a_.yaxis.set_major_formatter(VT.plt.FuncFormatter(lambda v, _: num(v, l, 0 if abs(v - round(v)) < 1e-6 else 1, False)))
        for i, d in enumerate(days):
            if d.weekday() == 0 and i: a_.axvline(i - 0.5, color='#edf0f3', lw=1, zorder=0)
        if ticks:
            idx = [i for i, d in enumerate(days) if d.day in (1, 5, 10, 15, 20, 25) or i == n - 1]
            a_.set_xticks(idx); a_.set_xticklabels([str(days[i].day) for i in idx], fontsize=12.5, color=MUT); a_.tick_params(axis='x', length=0, pad=5)
        else: a_.set_xticks([])
    def ttl(y, txt): fig.text(L0, y, txt, fontsize=13.5, fontweight='bold', color=INK, va='bottom')
    def leg(y, hs): fig.legend(handles=hs, loc='lower right', bbox_to_anchor=(L0 + W0, y - 0.006), ncol=len(hs), frameon=False, fontsize=11, labelcolor=MUT, handlelength=1.5, columnspacing=1.1, handletextpad=0.45)
    # A) temperature with its daily normal
    A = fig.add_axes([L0, 0.535, W0, 0.175]); frame(A)
    A.fill_between(x, tn, tx, color='#e6eaef', lw=0, zorder=1)
    xf = np.linspace(0, n - 1, (n - 1) * 20 + 1); tf = np.interp(xf, x, t); nf = np.interp(xf, x, tnd)
    A.fill_between(xf, nf, tf, where=tf >= nf, color=WARM, alpha=0.22, lw=0, zorder=2, interpolate=True); A.fill_between(xf, nf, tf, where=tf < nf, color=COLD, alpha=0.22, lw=0, zorder=2, interpolate=True)
    A.plot(x, tnd, color=NORM, lw=1.4, ls=(0, (5, 3)), zorder=3); A.plot(x, t, color=INK, lw=2.4, zorder=5, solid_capstyle='round')
    A.set_ylim(np.nanmin(tn) - 1, np.nanmax(tx) + 1.5)
    ttl(0.718, X['t']); leg(0.718, [Line2D([], [], color=INK, lw=2.4, label={'ru': 'факт', 'uz': 'fakt', 'en': 'actual'}[l]), Line2D([], [], color=NORM, lw=1.4, ls=(0, (5, 3)), label=X['tn']), Patch(fc='#e6eaef', label=X['band'])])
    # B) the daily anomaly against 0
    B = fig.add_axes([L0, 0.395, W0, 0.095]); frame(B)
    B.bar(x, np.nan_to_num(an), color=[WARM if v >= 0 else COLD for v in np.nan_to_num(an)], width=0.74, zorder=3); B.axhline(0, color=NORM, lw=1, zorder=4)
    m_ = max(1.0, float(np.nanmax(np.abs(an)))) * 1.2; B.set_ylim(-m_, m_); ttl(0.497, X['an']); leg(0.497, [Patch(fc=WARM, label=X['warm']), Patch(fc=COLD, label=X['cold'])])
    # C) daily precipitation
    C = fig.add_axes([L0, 0.245, W0, 0.095]); frame(C); C.bar(x, p, color=RAIN, width=0.74, zorder=3); C.set_ylim(0, max(float(p.max()) if n else 0, 0.5) * 1.25); ttl(0.347, X['pd'])
    # D) the running total against the normal running total (its own scale)
    D = fig.add_axes([L0, 0.085, W0, 0.11]); frame(D, True); cum = np.cumsum(p); cn = np.nancumsum(pnd) if np.isfinite(pnd).any() else None
    if cn is not None: D.plot(x, cn, color=NORM, lw=1.4, ls=(0, (5, 3)), zorder=4)
    D.plot(x, cum, color=CUM, lw=2.6, zorder=5); D.scatter([n - 1], [cum[-1]], s=34, color=CUM, edgecolors='white', linewidths=1.3, zorder=6)
    D.annotate(f"{num(cum[-1], l, 0)} {g('mm', l)}", (n - 1, cum[-1]), xytext=(-8, -14), textcoords='offset points', ha='right', fontsize=12, fontweight='bold', color=CUM, bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none'))
    D.set_ylim(0, max(float(cum.max()) if n else 1, float(cn[-1]) if cn is not None else 0, 1) * 1.25); ttl(0.202, X['pc'])
    leg(0.202, [Line2D([], [], color=CUM, lw=2.6, label={'ru': 'факт', 'uz': 'fakt', 'en': 'actual'}[l])] + ([Line2D([], [], color=NORM, lw=1.4, ls=(0, (5, 3)), label=f"{X['pcn']} ({num(pnorm, l, 0)} {g('mm', l)})")] if cn is not None else []))
    # the regions: a diverging bar around 0 °C and the precipitation in % of the normal against 100 %
    reg = sorted([r for r in (res.get('regions') or [])], key=_rank)
    X0, X1 = 0.705, 0.975
    if len(reg) > 1:
        fig.patches.append(FancyBboxPatch((X0 - 0.01, 0.07), X1 - X0 + 0.02, 0.81, boxstyle='round,pad=0,rounding_size=0.008', transform=fig.transFigure, fc='white', ec='#e1e5ea', lw=1, zorder=0))
        fig.text(X0 + 0.004, 0.855, X['reg'], fontsize=14, fontweight='bold', color=INK, va='center')
        k_ = len(reg); top, bot = 0.79, 0.10; rowh = (top - bot) / k_; nx0 = X0 + 0.004; tx0, tw = X0 + 0.088, 0.085; px0, pw = X0 + 0.185, 0.08
        fig.text(tx0 + tw / 2, 0.815, X['ta'], fontsize=10.5, color=MUT, ha='center', va='center'); fig.text(px0 + pw / 2, 0.815, X['pp'], fontsize=10.5, color=MUT, ha='center', va='center')
        TA = fig.add_axes([tx0, bot, tw, top - bot]); TA.axis('off'); PA = fig.add_axes([px0, bot, pw, top - bot]); PA.axis('off'); TA.set_zorder(5); PA.set_zorder(5)
        mt = max([abs(r['t_anom']) for r in reg if r.get('t_anom') is not None] + [0.5]) * 1.0; mp = max([r['p_pct'] for r in reg if r.get('p_pct') is not None] + [150])
        TA.set_xlim(-mt * 1.9, mt * 1.9); TA.set_ylim(-0.9, k_ - 0.5); TA.text(0, -0.75, '0 °C', fontsize=9.5, color=MUT, ha='center', va='center'); TA.axvline(0, color=NORM, lw=0.9)
        PA.set_xlim(0, mp * 1.45); PA.set_ylim(-0.9, k_ - 0.5); PA.axvline(100, color=NORM, lw=0.9, ls=(0, (3, 2)))
        PA.text(100, -0.75, '100%', fontsize=9.5, color=MUT, ha='center', va='center')
        for j, r in enumerate(reg):
            yy = k_ - 1 - j; yf = top - rowh * (j + 0.5)
            if j % 2 == 0: fig.patches.append(VT.Rectangle((X0 - 0.004, yf - rowh / 2), X1 - X0 + 0.008, rowh, transform=fig.transFigure, fc='#f5f7f9', ec='none', zorder=0.5))
            fig.text(nx0, yf, _short(r, l), fontsize=11.5, color=INK, va='center', zorder=2)
            v = r.get('t_anom')
            if v is not None:
                TA.barh(yy, v, color=WARM if v >= 0 else COLD, height=0.62)
                TA.text(v + (0.08 if v >= 0 else -0.08) * mt, yy, num(v, l, 1, True), fontsize=10.5, fontweight='bold', color=INK, va='center', ha='left' if v >= 0 else 'right')
            pv = r.get('p_pct')
            if pv is not None:
                PA.barh(yy, min(pv, mp * 1.2), color=WET if pv >= 100 else DRY, height=0.62, alpha=0.9)
                PA.text(min(pv, mp * 1.2) + mp * 0.04, yy, num(pv, l, 0) + '%', fontsize=10.5, fontweight='bold', color=INK, va='center', ha='left')
            else: PA.text(mp * 0.04, yy, '—', fontsize=10.5, color=MUT, va='center')
    else:
        rows = []
        if st.get('warmest'): rows += [(g('warmest', l), f"{fdate(st['warmest']['date'], l)} · {num(st['warmest']['value'], l)} °C"), (g('coldest', l), f"{fdate(st['coldest']['date'], l)} · {num(st['coldest']['value'], l)} °C")]
        rows.append(({'ru': 'Дней с осадками ≥1 мм', 'uz': 'Yog‘inli kunlar (≥1 mm)', 'en': 'Days with ≥1 mm'}[l], str(int((p >= S.WET_DAY_MM).sum()))))
        rows.append(({'ru': 'Дней теплее нормы', 'uz': 'Me’yordan iliq kunlar', 'en': 'Days warmer than normal'}[l], f"{int((np.nan_to_num(an) >= 0).sum())} / {n}"))
        for i, (k, v) in enumerate(rows):
            y = 0.84 - i * 0.07; fig.text(X0, y, k, fontsize=12.5, color=MUT, va='center'); fig.text(X1, y, v, fontsize=15, fontweight='bold', color=INK, ha='right', va='center')
    # footer: source, the normal, the method
    fig.text(0.035, 0.03, X['foot'], fontsize=9.2, color=MUT, va='center', wrap=True)
    fig._suptitle = None
    for tx_ in fig.texts:
        if tx_.get_text() == X['foot']: tx_._get_wrap_line_width = lambda: fig.bbox.width * 0.6
    VT.source(fig); fig.savefig(path, dpi=VT.DPI, facecolor=fig.get_facecolor())
    if svg:
        import matplotlib; matplotlib.rcParams['svg.fonttype'] = 'none'; fig.savefig(svg, format='svg', facecolor=fig.get_facecolor())
    VT.plt.close(fig); return path
