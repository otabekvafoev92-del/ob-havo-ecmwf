"""The 16:9 bulletin «Январь 2027 · Прогноз по декадам» from fc.json (forecast/seas5.py): three decade cards, a one-line conclusion, the regions × decades table.
  python -m forecast.render fc.json out_dir [--langs ru,uz,en]   → bulletin_{lang}.png and .svg"""
import sys, json, pathlib, argparse
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'tools'))
import video_template as VT
from video_config import BRAND_COLORS as BC
from matplotlib.patches import FancyBboxPatch, Rectangle
from reanalysis.texts.build import num
from reanalysis.charts.daily import _rank

MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
MNOM = {'ru': ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'], 'uz': [m.capitalize() for m in MON['uz']], 'en': MON['en']}
TX = {
    'ru': dict(h='{m} {y} · Прогноз по декадам', sub='Узбекистан', dec='{a}–{b} {m}', t='Температура', p='Осадки', norm='норма', range='диапазон P10–P90', nosig='Нет явного сигнала',
               warm='вероятнее теплее нормы', cold='вероятнее холоднее нормы', nearT='вероятнее около нормы', wet='вероятнее влажнее нормы', dry='вероятнее суше нормы', nearP='осадки около нормы',
               reg='По регионам: отклонение температуры, °C · осадки, % нормы', test='ТЕСТОВЫЕ ДАННЫЕ', ens='Ансамблевый прогноз. Диапазон показывает разброс сценариев.',
               foot='{model}, прогон {init}, {mem} участников; ретропрогнозы {hc} для учёта смещения и терцилей. Норма: ERA5-Land 1991–2020. Средние по площади ячеек внутри границ.',
               prob='вероятность', sig='Сигнал'),
    'uz': dict(h='{m} {y} · O‘n kunliklar prognozi', sub='O‘zbekiston', dec='{a}–{b} {m}', t='Harorat', p='Yog‘in', norm='me’yor', range='oraliq P10–P90', nosig='Aniq signal yo‘q',
               warm='me’yordan iliqroq bo‘lishi ehtimoli yuqori', cold='me’yordan sovuqroq bo‘lishi ehtimoli yuqori', nearT='me’yor atrofida', wet='me’yordan ko‘p yog‘in ehtimoli', dry='me’yordan kam yog‘in ehtimoli', nearP='yog‘in me’yor atrofida',
               reg='Hududlar bo‘yicha: harorat farqi, °C · yog‘in, me’yorga %', test='SINOV MA’LUMOTLARI', ens='Ansambl prognozi. Oraliq ssenariylar tarqoqligini ko‘rsatadi.',
               foot='{model}, ishga tushirilgan {init}, {mem} a’zo; siljish va tertillar uchun retroprognozlar {hc}. Me’yor: ERA5-Land 1991–2020. Chegaralar ichida katak maydoni bo‘yicha o‘rtacha.',
               prob='ehtimol', sig='Signal'),
    'en': dict(h='{m} {y} · Forecast by decades', sub='Uzbekistan', dec='{m} {a}–{b}', t='Temperature', p='Precipitation', norm='normal', range='P10–P90 range', nosig='No clear signal',
               warm='likely warmer than normal', cold='likely colder than normal', nearT='likely near normal', wet='likely wetter than normal', dry='likely drier than normal', nearP='near-normal precipitation',
               reg='By region: temperature anomaly, °C · precipitation, % of normal', test='TEST DATA', ens='Ensemble forecast. The range shows the spread of scenarios.',
               foot='{model}, run {init}, {mem} members; hindcasts {hc} for the bias and the terciles. Normal: ERA5-Land 1991–2020. Area-weighted means within the borders.',
               prob='probability', sig='Signal')}
WARM, COLD, INK, MUT, GRID, WET, DRY, NONE = '#d6452b', '#2f74c0', '#15202b', '#5b6675', '#e3e7ec', '#1f8a70', '#b5762c', '#9aa3ad'


def tcol(v, m=3.0):
    import matplotlib; c = matplotlib.colormaps['RdBu_r']((np.clip(v, -m, m) + m) / (2 * m)); return c


def pcol(v):
    import matplotlib; c = matplotlib.colormaps['BrBG'](np.clip(v, 0, 200) / 200); return c


def signal_text(d, X):
    st = {'above': X['warm'], 'below': X['cold'], 'near': X['nearT']}.get(d.get('sig_t')); sp = {'above': X['wet'], 'below': X['dry'], 'near': X['nearP']}.get(d.get('sig_p')); return st, sp


def conclusion(fc, X, l):
    """One short line for the country, only from what the ensemble supports."""
    uz = next(t for t in fc['territories'] if t['id'] == 'UZ'); sig = [(k, d) for k, d in enumerate(uz['decades']) if d and d.get('sig_t') in ('above', 'below')]
    if not sig: return X['nosig'] + ' ' + {'ru': 'по температуре в целом по стране.', 'uz': '— mamlakat bo‘yicha harorat.', 'en': 'for the country’s temperature.'}[l]
    k, d = max(sig, key=lambda x: max(x[1]['prob_t'])); i = 2 if d['sig_t'] == 'above' else 0; m = fc['meta']['month'] - 1; D = fc['decades'][k]
    dec = X['dec'].format(a=int(D['start'][-2:]), b=int(D['end'][-2:]), m=MON[l][m])
    w = X['warm'] if i == 2 else X['cold']
    return {'ru': f"{dec}: {w} ({round(d['prob_t'][i] * 100)}% {X['prob']}), отклонение {num(d['t_anom'], l, 1, True)} °C.",
            'uz': f"{dec}: {w} ({X['prob']} {round(d['prob_t'][i] * 100)}%), farq {num(d['t_anom'], l, 1, True)} °C.",
            'en': f"{dec}: {w} ({round(d['prob_t'][i] * 100)}% {X['prob']}), anomaly {num(d['t_anom'], l, 1, True)} °C."}[l]


def render(fc, l, png, svg=None):
    X = TX[l]; M = dict(fc['meta']); M['init'] = M.get('init') or M.get('run') or (M.get('updated') or '')[:10]; M.setdefault('hindcast_years', M.get('reforecast_years', '')); m = M['month'] - 1; fig = VT.new_fig(); fig.patch.set_facecolor('#f7f8fa')
    VT.header(fig, X['h'].format(m=MNOM[l][m], y=M['year']), X['sub'], f"{M['model']} · {'прогон' if l == 'ru' else 'run' if l == 'en' else 'ishga tushirilgan'} {M['init']} · {M['members']} {'участн.' if l == 'ru' else 'members' if l == 'en' else 'a’zo'}")
    if M.get('synthetic'): fig.text(0.47, 0.952, X['test'], fontsize=12, fontweight='bold', color='white', va='center', zorder=20, bbox=dict(boxstyle='round,pad=0.35', fc=BC['danger'], ec='none'))
    uz = next(t for t in fc['territories'] if t['id'] == 'UZ')
    # the three decade cards
    W_, G = 0.296, 0.0145
    import datetime as _dt
    for k, (D, d) in enumerate(zip(fc['decades'], uz['decades'])):
        x0 = 0.035 + k * (W_ + G); y0, h = 0.60, 0.29
        fig.patches.append(FancyBboxPatch((x0, y0), W_, h, boxstyle='round,pad=0,rounding_size=0.008', transform=fig.transFigure, fc='white' if d else '#f1f3f6', ec='#e1e5ea', lw=1, zorder=1))
        fig.text(x0 + 0.016, y0 + h - 0.028, X['dec'].format(a=int(D['start'][-2:]), b=int(D['end'][-2:]), m=MON[l][m]), fontsize=15, fontweight='bold', color=INK if d else MUT, va='center')
        fig.text(x0 + W_ - 0.016, y0 + h - 0.028, f"{D['days']} {'дн.' if l == 'ru' else 'kun' if l == 'uz' else 'days'}", fontsize=11.5, color=MUT, ha='right', va='center')
        if not d:
            past = _dt.date.fromisoformat(D['start']) <= _dt.date.today()
            st = {'ru': ('Декада уже идёт или прошла', 'прогноз считается только на будущие дни') if past else ('Прогноз появится позже', ''),
                  'uz': ('O‘n kunlik boshlangan yoki o‘tgan', 'prognoz faqat kelgusi kunlarga') if past else ('Prognoz keyinroq chiqadi', ''),
                  'en': ('This decade has started or is over', 'forecasts cover future days only') if past else ('Forecast coming later', '')}[l]
            fig.text(x0 + W_ / 2, y0 + h / 2 + 0.01, st[0], fontsize=15, fontweight='bold', color=MUT, ha='center', va='center'); fig.text(x0 + W_ / 2, y0 + h / 2 - 0.03, st[1], fontsize=11.5, color=MUT, ha='center', va='center')
            continue
        r_ = d.get('skill_t_r')
        if r_ is not None:
            lvl = 0 if r_ < 0.3 else 1 if r_ < 0.5 else 2; col = ('#b5762c', '#5b6675', '#1f8a70')[lvl]
            tag = {'ru': ('надёжность низкая', 'надёжность средняя', 'надёжность хорошая'), 'uz': ('ishonchlilik past', 'ishonchlilik o‘rtacha', 'ishonchlilik yaxshi'), 'en': ('low reliability', 'moderate reliability', 'good reliability')}[l][lvl]
            fig.text(x0 + W_ - 0.016, y0 + h - 0.062, f"{tag} · r={num(r_, l, 2)}", fontsize=10.5, color='white', ha='right', va='center', bbox=dict(boxstyle='round,pad=0.25', fc=col, ec='none'))
        # temperature
        tc = WARM if d['t_anom'] >= 0 else COLD
        fig.text(x0 + 0.016, y0 + 0.215, X['t'], fontsize=11.5, color=MUT, va='center')
        fig.text(x0 + 0.016, y0 + 0.175, f"{num(d['t_med'], l)} °C", fontsize=26, fontweight='bold', color=INK, va='center')
        fig.text(x0 + W_ - 0.016, y0 + 0.175, f"{num(d['t_anom'], l, 1, True)} °C", fontsize=15, fontweight='bold', color='white', ha='right', va='center', bbox=dict(boxstyle='round,pad=0.35', fc=tc, ec='none'))
        fig.text(x0 + 0.016, y0 + 0.137, f"{X['norm']} {num(d['t_norm'], l)} °C · {X['range']} {num(d['t_p10'], l)}…{num(d['t_p90'], l)} °C", fontsize=10.5, color=MUT, va='center')
        # precipitation
        pv = d.get('p_pct'); pc = WET if (pv or 0) >= 100 else DRY
        fig.text(x0 + 0.016, y0 + 0.103, X['p'], fontsize=11.5, color=MUT, va='center')
        fig.text(x0 + 0.016, y0 + 0.065, f"{num(d['p_med'], l, 0)} {'мм' if l == 'ru' else 'mm'}", fontsize=26, fontweight='bold', color=INK, va='center')
        fig.text(x0 + W_ - 0.016, y0 + 0.065, (num(pv, l, 0) + ' %') if pv is not None else '—', fontsize=15, fontweight='bold', color='white', ha='right', va='center', bbox=dict(boxstyle='round,pad=0.35', fc=pc if pv is not None else NONE, ec='none'))
        fig.text(x0 + 0.016, y0 + 0.027, f"{X['norm']} {num(d['p_norm'], l, 0)} {'мм' if l == 'ru' else 'mm'} · P10–P90 {num(d['p_p10'], l, 0)}…{num(d['p_p90'], l, 0)}", fontsize=10.5, color=MUT, va='center')
    # the conclusion
    uz_ = next(t for t in fc['territories'] if t['id'] == 'UZ'); cm_ = [(k, x) for k, x in enumerate(uz_['decades']) if x and x.get('comment')]
    if cm_:
        import textwrap; y_ = 0.585
        for k, x in cm_[:2]:
            D = fc['decades'][k]; lab = X['dec'].format(a=int(D['start'][-2:]), b=int(D['end'][-2:]), m=MON[l][m])
            for j, line in enumerate(textwrap.wrap(f"{lab}: {x['comment'][l]}", 165)[:2]):
                fig.text(0.035, y_, ('💬 ' if False else ('• ' if j == 0 else '  ')) + line, fontsize=12.5, fontweight='bold' if j == 0 else 'normal', color=INK, va='center'); y_ -= 0.026
    else: fig.text(0.035, 0.565, '• ' + conclusion(fc, X, l), fontsize=13.5, fontweight='bold', color=INK, va='center')
    # the regions × decades table
    reg = sorted([t for t in fc['territories'] if t['id'] != 'UZ'], key=_rank); k_ = len(reg)
    fig.text(0.035, 0.52, X['reg'], fontsize=13, fontweight='bold', color=INK, va='center')
    top, bot = 0.49, 0.085; rh = (top - bot) / (k_ / 2); colw = 0.465
    for half in (0, 1):
        x0 = 0.035 + half * (colw + 0.0)
        for kk in range(3):
            D = fc['decades'][kk]; cx = x0 + 0.155 + kk * 0.1
            fig.text(cx + 0.045, top + 0.012, X['dec'].format(a=int(D['start'][-2:]), b=int(D['end'][-2:]), m=MON[l][m][:3] + ('.' if l != 'en' else '')), fontsize=10.5, color=MUT, ha='center', va='center')
    for j, t in enumerate(reg):
        half, row = (0, j) if j < (k_ + 1) // 2 else (1, j - (k_ + 1) // 2); x0 = 0.035 + half * colw; yf = top - rh * (row + 0.5)
        if row % 2 == 0: fig.patches.append(Rectangle((x0, yf - rh / 2), colw - 0.015, rh, transform=fig.transFigure, fc='#eef1f4', ec='none', zorder=0.5))
        nm = t['name'][l]; nm = {'Ташкент': 'г. Ташкент', 'Toshkent': 'Toshkent sh.', 'Tashkent': 'Tashkent city'}.get(nm, nm).replace(' viloyati', '').replace(' обл.', '').replace(' Region', '').replace('Republic of ', '').replace(' Respublikasi', '')
        fig.text(x0 + 0.006, yf, nm, fontsize=11.5, color=INK, va='center')
        for kk, d in enumerate(t['decades']):
            cx = x0 + 0.155 + kk * 0.1
            if not d: fig.text(cx + 0.045, yf, '—', fontsize=11.5, color=MUT, ha='center', va='center'); continue
            ta = d['t_anom']; pv = d.get('p_pct')
            fig.text(cx + 0.022, yf, num(ta, l, 1, True), fontsize=11.5, fontweight='bold', color=INK if abs(ta) < 1.8 else 'white', ha='center', va='center', bbox=dict(boxstyle='round,pad=0.28', fc=tcol(ta), ec='none') if d.get('sig_t') in ('above', 'below') else dict(boxstyle='round,pad=0.28', fc='white', ec=NONE, lw=0.8, ls=(0, (2, 2))))
            fig.text(cx + 0.068, yf, (num(pv, l, 0) + '%') if pv is not None else '—', fontsize=11.5, fontweight='bold', color=INK, ha='center', va='center', bbox=dict(boxstyle='round,pad=0.28', fc=pcol(pv), ec='none', alpha=0.85) if (pv is not None and d.get('sig_p') in ('above', 'below')) else dict(boxstyle='round,pad=0.28', fc='white', ec=NONE, lw=0.8, ls=(0, (2, 2))))
    # the legend of the table and the footer
    fig.text(0.035, 0.064, {'ru': 'Цветная ячейка — ансамбль уверенно выделяет категорию (≥50 % и на 15 п. впереди противоположной); пунктир — нет явного сигнала.',
                            'uz': 'Rangli katak — ansambl toifani ishonchli ajratadi (≥50 % va qarama-qarshisidan 15 b. oldinda); punktir — aniq signal yo‘q.',
                            'en': 'Coloured cell — the ensemble clearly favours a category (≥50 % and 15 points ahead of the opposite); dashed — no clear signal.'}[l], fontsize=10, color=MUT, va='center')
    import textwrap
    ft = X['foot'].format(model=M['model'], init=M['init'], mem=M['members'], hc=M['hindcast_years'], upd=M['updated'].replace('T', ' ').replace('Z', '')) + ' ' + X['ens']
    fig.text(0.035, 0.03, '\n'.join(textwrap.wrap(ft, 150)), fontsize=9.5, color=MUT, va='center', linespacing=1.4)
    VT.source(fig); fig.savefig(png, dpi=VT.DPI, facecolor=fig.get_facecolor())
    if svg:
        import matplotlib; matplotlib.rcParams['svg.fonttype'] = 'none'; fig.savefig(svg, format='svg', facecolor=fig.get_facecolor())
    VT.plt.close(fig)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('fc'); ap.add_argument('out'); ap.add_argument('--langs', default='ru,uz,en'); ap.add_argument('--prefix', default='bulletin'); a = ap.parse_args()
    fc = json.loads(pathlib.Path(a.fc).read_text(encoding='utf-8')); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for l in a.langs.split(','): render(fc, l, out / f'{a.prefix}_{l}.png', out / f'{a.prefix}_{l}.svg')
