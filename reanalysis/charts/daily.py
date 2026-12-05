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
    days = [__import__('datetime').date.fromisoformat(d) for d in series['days']]; x = np.arange(len(days))
    ax = fig.add_axes([0.05, 0.47, 0.68, 0.38]); ax.set_facecolor('white')
    t = np.array(series['t'], float); tn = np.array(series['tn'], float); tx = np.array(series['tx'], float)
    ax.fill_between(x, tn, tx, color='#f0d9c8', alpha=0.7, lw=0, label=None); ax.plot(x, t, color=BC['temp'], lw=3.2, solid_capstyle='round', zorder=5)
    if st.get('t_norm') is not None: ax.axhline(st['t_norm'], color='#2f5fc4', lw=2, ls=(0, (5, 3)), zorder=4)
    ax.set_xlim(-0.5, len(days) - 0.5); [s.set_visible(False) for s in ax.spines.values()]; ax.grid(axis='y', color=BC['line'], lw=1); ax.set_xticks([]); ax.tick_params(axis='y', labelsize=13, colors=BC['muted'], length=0)
    lo = np.nanmin(tn) if np.isfinite(tn).any() else 0; hi = np.nanmax(tx) if np.isfinite(tx).any() else 1; ax.set_ylim(lo - 1, hi + 1)
    fig.text(0.05, 0.875, f"{g('tmean', l)}, °C", fontsize=15, fontweight='bold', color=BC['ink'], va='center')
    if st.get('t_norm') is not None: fig.text(0.73, 0.875, f"- - {g('normal', l)} {num(st['t_norm'], l)} °C", fontsize=13, color='#2f5fc4', ha='right', va='center')
    bx = fig.add_axes([0.05, 0.16, 0.68, 0.24]); p = np.array(series['p'], float); bx.bar(x, np.nan_to_num(p), color=BC['rain'], width=0.72, zorder=3)
    bx.set_xlim(-0.5, len(days) - 0.5); [s.set_visible(False) for s in bx.spines.values()]; bx.grid(axis='y', color=BC['line'], lw=1, zorder=0); bx.tick_params(axis='y', labelsize=13, colors=BC['muted'], length=0)
    step = max(1, len(days) // 15); bx.set_xticks(x[::step]); bx.set_xticklabels([str(d.day) for d in days[::step]], fontsize=13, color=BC['muted']); bx.tick_params(axis='x', length=0)
    fig.text(0.05, 0.43, f"{g('precip_acc', l)}, {g('mm', l)}", fontsize=15, fontweight='bold', color=BC['ink'], va='center')
    # the figures on the right
    X0 = 0.76; rows = [(g('tmean', l), f"{num(st.get('t_mean'), l)} °C"), (g('anomaly', l), f"{num(st.get('t_anom'), l, 1, True)} °C"), (g('normal', l), f"{num(st.get('t_norm'), l)} °C"),
                       (g('precip_acc', l), f"{num(st.get('p_total'), l, 0)} {g('mm', l)}"), (g('normal', l) + ', ' + g('mm', l), num(st.get('p_norm'), l, 0)),
                       (g('precip_pct', l), (num(st['p_pct'], l, 0) + ' %') if st.get('p_pct') is not None else (num(st.get('p_dev'), l, 0, True) + ' ' + g('mm', l)))]
    if st.get('warmest'): rows += [(g('warmest', l), f"{fdate(st['warmest']['date'], l)} · {num(st['warmest']['value'], l)} °C"), (g('coldest', l), f"{fdate(st['coldest']['date'], l)} · {num(st['coldest']['value'], l)} °C")]
    for i, (k, v) in enumerate(rows):
        y = 0.84 - i * 0.075; fig.text(X0, y, k, fontsize=13, color=BC['muted'], va='center'); fig.text(0.975, y, v, fontsize=17, fontweight='bold', color=BC['ink'], ha='right', va='center')
    if res.get('synthetic'): fig.text(0.5, 0.5, SYNTH[l], fontsize=44, fontweight='bold', color=BC['danger'], alpha=0.16, ha='center', va='center', rotation=18, zorder=40)
    VT.source(fig); fig.savefig(path, dpi=VT.DPI, facecolor='white'); VT.plt.close(fig); return path
