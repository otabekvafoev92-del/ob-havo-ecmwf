"""Maps of the regions: temperature anomaly (diverging, blue = below normal, red = above) and precipitation as % of the normal (brown = drier, blue-green = wetter).
Colour-blind-safe ColorBrewer RdBu / BrBG; the scale, unit, min/max, period, source and territory are on every map."""
import sys, pathlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'tools'))
import video_template as VT, video_config as VC
from video_config import BRAND_COLORS as BC
import matplotlib, matplotlib.cm as cm, matplotlib.colors as mc
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
from reanalysis.config import settings as S
from reanalysis.texts.dictionary import g, SYNTH
from reanalysis.texts.build import title, num, fdate


def _patches(ax, geom, **kw):
    polys = list(geom.geoms) if geom.geom_type == 'MultiPolygon' else [geom]
    for pg in polys:
        verts, codes = [], []
        for ring in [pg.exterior] + list(pg.interiors):
            c = np.asarray(ring.coords); verts += list(c); codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts, codes), **kw))


def region_map(res, geoms, l, path, mode='t', highlight=None):
    """res['regions']: [{id,name{},t_anom,p_pct,p_dev,p_total}]; geoms: {id: shapely geometry}. mode 't' temperature anomaly, 'p' precipitation."""
    P = res['period']; reg = res['regions']; fig = VT.new_fig()
    sub = f"{S.SOURCE_LABEL} · {g('normal', l)} {S.NORMAL_PERIOD[0]}–{S.NORMAL_PERIOD[1]}"
    ttl = f"{g('anomaly', l)}: {g('tmean', l).lower()}" if mode == 't' else g('precip_pct', l)
    VT.header(fig, f"{ttl} · {res['territory']['name'][l]}", f"{fdate(P['start'], l)} — {fdate(P['end'], l)}", sub)
    ax = fig.add_axes([0.02, 0.1, 0.72, 0.78]); ax.axis('off')
    if mode == 't':
        vals = {r['id']: r.get('t_anom') for r in reg}; m = max([abs(v) for v in vals.values() if v is not None] + [2.0]); m = float(np.ceil(m)); norm = mc.Normalize(-m, m); cmap = matplotlib.colormaps['RdBu_r']; unit = '°C'
    else:
        vals = {r['id']: r.get('p_pct') for r in reg}; norm = mc.TwoSlopeNorm(vmin=0, vcenter=100, vmax=200); cmap = matplotlib.colormaps['BrBG']; unit = '%'
    xs, ys = [], []
    for r in reg:
        v = vals[r['id']]; geom = geoms[r['id']]; fc = cmap(norm(min(v, 200) if (mode == 'p' and v is not None) else v)) if v is not None else '#e6e6e6'
        _patches(ax, geom, fc=fc, ec='white', lw=1.6, zorder=2, hatch=None if v is not None else '///'); b = geom.bounds; xs += [b[0], b[2]]; ys += [b[1], b[3]]
        c = geom.representative_point()
        lab = (num(v, l, 1, True) if mode == 't' else num(v, l, 0) + '%') if v is not None else (num(r.get('p_dev'), l, 0, True) + ' ' + g('mm', l) if mode == 'p' else '—')
        short = r['name'][l].replace(' viloyati', '').replace(' обл.', '').replace(' Region', '')
        ax.text(c.x, c.y, f"{short}\n{lab}", ha='center', va='center', fontsize=10.5, fontweight='bold', color='#15202b', zorder=5, linespacing=1.15,
                bbox=dict(boxstyle='round,pad=0.18', fc='white', ec='none', alpha=0.72))
    ax.set_xlim(min(xs) - 0.2, max(xs) + 0.2); ax.set_ylim(min(ys) - 0.2, max(ys) + 0.2); ax.set_aspect(1 / np.cos(np.radians(41.5)))
    # the scale
    cax = fig.add_axes([0.78, 0.55, 0.03, 0.3]); sm = cm.ScalarMappable(norm=norm, cmap=cmap); cb = fig.colorbar(sm, cax=cax); cb.outline.set_visible(False); cb.ax.tick_params(labelsize=12, colors=BC['muted'], length=0)
    fig.text(0.78, 0.89, unit, fontsize=15, fontweight='bold', color=BC['ink'], va='center')
    fig.text(0.78, 0.5, (g('anomaly', l) + ' = fact − normal') if mode == 't' else ('% = fact ÷ normal × 100'), fontsize=11.5, color=BC['muted'], va='top', wrap=True)
    v_ok = [v for v in vals.values() if v is not None]
    if v_ok: fig.text(0.78, 0.42, f"min {num(min(v_ok), l, 1 if mode == 't' else 0)} · max {num(max(v_ok), l, 1 if mode == 't' else 0)} {unit}", fontsize=13, color=BC['ink'], va='center')
    fig.text(0.78, 0.35, f"{g('source', l)}:\n{S.SOURCE_LABEL}, C3S/ECMWF\n{g('spatial', l)}", fontsize=11.5, color=BC['muted'], va='top')
    if any(v is None for v in vals.values()): fig.text(0.78, 0.2, ('штриховка — норма близка к нулю, показан мм' if l == 'ru' else 'shading — normal near zero, mm shown' if l == 'en' else 'shtrix — me’yor nolga yaqin, mm ko‘rsatilgan'), fontsize=11, color=BC['muted'], va='top')
    if res.get('synthetic'): fig.text(0.4, 0.5, SYNTH[l], fontsize=46, fontweight='bold', color=BC['danger'], alpha=0.16, ha='center', va='center', rotation=18, zorder=40)
    VT.source(fig); fig.savefig(path, dpi=VT.DPI, facecolor='white'); VT.plt.close(fig); return path
