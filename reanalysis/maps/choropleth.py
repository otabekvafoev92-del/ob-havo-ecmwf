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


# where each region's label stands (lon, lat): outside the country, right next to the region
LABEL_AT = {'R3': (57.6, 46.1), 'R4': (58.4, 40.6), 'R5': (63.6, 44.7), 'R11': (61.6, 38.7), 'R12': (64.0, 37.1), 'R6': (69.6, 36.6), 'R7': (69.4, 38.9),
            'R10': (66.6, 42.1), 'R9': (68.3, 42.8), 'R13': (69.9, 43.5), 'R8': (72.3, 42.7), 'R1': (73.3, 41.9), 'R0': (74.6, 40.8), 'R2': (73.6, 39.6)}


def region_map(res, geoms, l, path, mode='t', highlight=None):
    """res['regions']: [{id,name{},t_anom,p_pct,p_dev,p_total}]; geoms: {id: shapely geometry}. mode 't' temperature anomaly, 'p' precipitation."""
    P = res['period']; reg = res['regions']; fig = VT.new_fig()
    sub = f"{S.SOURCE_LABEL} · {g('normal', l)} {S.NORMAL_PERIOD[0]}–{S.NORMAL_PERIOD[1]}"
    ttl = f"{g('anomaly', l)}: {g('tmean', l).lower()}" if mode == 't' else g('precip_pct', l)
    VT.header(fig, f"{ttl} · {res['territory']['name'][l]}", f"{fdate(P['start'], l)} — {fdate(P['end'], l)}", sub)
    ax = fig.add_axes([0.02, 0.08, 0.74, 0.82]); ax.axis('off')
    if mode == 't':
        vals = {r['id']: r.get('t_anom') for r in reg}; m = max([abs(v) for v in vals.values() if v is not None] + [2.0]); m = float(np.ceil(m)); norm = mc.Normalize(-m, m); cmap = matplotlib.colormaps['RdBu_r']; unit = '°C'
    else:
        vals = {r['id']: r.get('p_pct') for r in reg}; norm = mc.TwoSlopeNorm(vmin=0, vcenter=100, vmax=200); cmap = matplotlib.colormaps['BrBG']; unit = '%'
    xs, ys = [], []; pts = []
    for r in reg:
        v = vals[r['id']]; geom = geoms[r['id']]; fc = cmap(norm(min(v, 200) if (mode == 'p' and v is not None) else v)) if v is not None else '#e6e6e6'
        _patches(ax, geom, fc=fc, ec='white', lw=1.6, zorder=2, hatch=None if v is not None else '///'); b = geom.bounds; xs += [b[0], b[2]]; ys += [b[1], b[3]]
        c = geom.representative_point()
        lab = (num(v, l, 1, True) if mode == 't' else num(v, l, 0) + '%') if v is not None else (num(r.get('p_dev'), l, 0, True) + ' ' + g('mm', l) if mode == 'p' else '—')
        short = r['name'][l].replace(' viloyati', '').replace(' обл.', '').replace(' Region', '')
        pts.append((c.x, c.y, f"{short}  {lab}", fc, r['id']))
    # the labels just OUTSIDE the border, each next to its own region, scattered freely; a short thin line to the region (nothing covers the colours)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); kx = np.cos(np.radians(41.5)); lx, ly = [x0, x1], [y0, y1]
    for px, py, txt, fc, rid in pts:
        tx, ty = LABEL_AT.get(rid if isinstance(rid, str) else f'R{rid}', (px, py))
        ax.plot([px], [py], 'o', ms=5, mfc='#15202b', mec='white', mew=1.2, zorder=6)
        ax.annotate(txt, xy=(px, py), xytext=(tx, ty), ha='center', va='center', fontsize=12, fontweight='bold', color='#15202b', zorder=7, annotation_clip=False,
                    bbox=dict(boxstyle='round,pad=0.32', fc='white', ec=fc, lw=2.2), arrowprops=dict(arrowstyle='-', color='#15202b', alpha=0.6, lw=1.0, shrinkA=0, shrinkB=2))
        lx.append(tx); ly.append(ty)
    ax.set_xlim(min(lx) - 1.4, max(lx) + 1.4); ax.set_ylim(min(ly) - 0.4, max(ly) + 0.4); ax.set_aspect(1 / kx)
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
