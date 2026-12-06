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
        pts.append((c.x, c.y, f"{short}  {lab}", fc))
    # the labels OUTSIDE the map, in two columns (the west of the country on the left, the east on the right), each sorted north → south
    # and joined to its region by a thin elbow line: no label covers a colour and no two lines cross
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); kx = np.cos(np.radians(41.5))
    import itertools
    def _cross(p1, p2, q1, q2):
        d = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return d(p1, p2, q1) * d(p1, p2, q2) < 0 and d(q1, q2, p1) * d(q1, q2, p2) < 0
    def _place(ids, side):  # the best order of the labels in one column: no crossing lines first, then the shortest lines
        n = len(ids); top, bot = y1 + 0.3, y0 - 0.3; slots = [top - (top - bot) * (k + 0.5) / n for k in range(n)]
        kink = x0 - 0.45 if side == 'L' else x1 + 0.45; best = None
        for perm in itertools.permutations(ids):
            segs = [((kink, sy), (pts[i][0], pts[i][1])) for i, sy in zip(perm, slots)]
            cr = sum(_cross(*segs[u], *segs[v]) for u in range(n) for v in range(u + 1, n)); ln = sum(np.hypot((a[0] - b[0]) * kx, a[1] - b[1]) for a, b in segs)
            sc = (cr, ln)
            if best is None or sc < best[0]: best = (sc, perm)
        return best[0], list(zip(best[1], slots)), kink
    idx = sorted(range(len(pts)), key=lambda i: pts[i][0]); best = None
    for k in range(max(1, len(pts) // 2 - 1), min(len(pts), len(pts) // 2 + 2)):   # how many go to the left: the split with the fewest crossings
        if k > 8 or len(pts) - k > 8: continue
        L_, R_ = _place(idx[:k], 'L'), _place(idx[k:], 'R'); sc = (L_[0][0] + R_[0][0], L_[0][1] + R_[0][1])
        if best is None or sc < best[0]: best = (sc, L_, R_)
    for (sc, slots, kink), side in ((best[1], 'L'), (best[2], 'R')):
        tx = x0 - 1.0 if side == 'L' else x1 + 1.0
        for i, ty in slots:
            px, py, txt, fc = pts[i]
            ax.plot([px], [py], 'o', ms=5, mfc='#15202b', mec='white', mew=1.2, zorder=6)
            ax.plot([px, kink, tx], [py, ty, ty], color='#15202b', alpha=0.55, lw=0.9, zorder=5, solid_capstyle='round')
            ax.text(tx + (-0.08 if side == 'L' else 0.08), ty, txt, ha='right' if side == 'L' else 'left', va='center', fontsize=12.5, fontweight='bold', color='#15202b', zorder=7,
                    bbox=dict(boxstyle='round,pad=0.35', fc='white', ec=fc, lw=2.2))
    ax.set_xlim(x0 - 5.2, x1 + 5.2); ax.set_ylim(y0 - 0.6, y1 + 0.6); ax.set_aspect(1 / kx)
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
