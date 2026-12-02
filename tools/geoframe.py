"""Latitude / longitude labels OUTSIDE every map of a figure (the little ticks and "40°N", "65°E" in the margin) — for all videos and pictures.
Use: `import geoframe; geoframe.install()` once at the top of a script; every matplotlib figure it saves then gets the labels (Figure.savefig is wrapped).
A map axes = a lon/lat axes: axes off, limits inside the world, big enough, with an image on it. Charts, legends and colour bars are left alone.
The labels need a margin: when the map touches the figure's edge, the axes is shrunk a little to free it (so the labels never get cut off)."""
import math
import matplotlib
from matplotlib.figure import Figure

INK = '#5b6b86'


def _is_map(fig, ax):
    if getattr(ax, '_geoframe_done', False) or ax.axison: return False
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim(); p = ax.get_position()
    if not (-180 <= min(x0, x1) and max(x0, x1) <= 360 and -90 <= min(y0, y1) and max(y0, y1) <= 90): return False
    if not (0.8 <= abs(x1 - x0) <= 240 and 0.8 <= abs(y1 - y0) <= 120): return False
    if p.width < 0.38 or p.height < 0.25: return False  # a map is big; a legend or an inset is not
    return len(ax.images) > 0 or len(ax.collections) > 0 or len(ax.lines) > 3


def _step(span):
    for s in (0.5, 1, 2, 2.5, 5, 10, 15, 20, 30):
        if span / s <= 7: return s
    return 45


def _ticks(a, b, s):
    lo, hi = min(a, b), max(a, b); t = math.ceil(lo / s - 1e-9) * s; out = []
    while t <= hi + 1e-9: out.append(round(t, 4)); t += s
    return out


def _lab(v, pos, neg):
    v = ((v + 180) % 360) - 180 if pos == 'E' else v
    d = abs(v); txt = f'{d:g}' if abs(d - round(d)) > 1e-6 else f'{int(round(d))}'
    return f'{txt}°{pos if v >= 0 else neg}' if abs(v) > 1e-9 else '0°'


def decorate(fig):
    W, H = fig.get_size_inches() * fig.dpi
    for ax in list(fig.axes):
        if not _is_map(fig, ax): continue
        ax._geoframe_done = True
        p = ax.get_position(); px, py = 74 / W, 34 / H  # the room the labels need (74 px at the sides, 34 px above and below)
        nx0, nx1, ny0, ny1 = max(p.x0, px), min(p.x1, 1 - px), max(p.y0, py), min(p.y1, 1 - py)
        if (nx0, nx1, ny0, ny1) != (p.x0, p.x1, p.y0, p.y1): ax.set_position([nx0, ny0, nx1 - nx0, ny1 - ny0])
        x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim(); fs = max(8, min(14, H / 80))
        tx, ty = ax.get_xaxis_transform(), ax.get_yaxis_transform()
        kw = dict(fontsize=fs, color=INK, fontweight='bold', clip_on=False, zorder=50)
        sx, sy = _step(abs(x1 - x0)), _step(abs(y1 - y0))
        for v in _ticks(x0, x1, sx):
            ax.plot([v, v], [-0.012, 0], transform=tx, color=INK, lw=1.2, clip_on=False, zorder=50); ax.plot([v, v], [1, 1.012], transform=tx, color=INK, lw=1.2, clip_on=False, zorder=50)
            ax.text(v, -0.018, _lab(v, 'E', 'W'), transform=tx, ha='center', va='top', **kw); ax.text(v, 1.018, _lab(v, 'E', 'W'), transform=tx, ha='center', va='bottom', **kw)
        for v in _ticks(y0, y1, sy):
            ax.plot([-0.008, 0], [v, v], transform=ty, color=INK, lw=1.2, clip_on=False, zorder=50); ax.plot([1, 1.008], [v, v], transform=ty, color=INK, lw=1.2, clip_on=False, zorder=50)
            ax.text(-0.012, v, _lab(v, 'N', 'S'), transform=ty, ha='right', va='center', **kw); ax.text(1.012, v, _lab(v, 'N', 'S'), transform=ty, ha='left', va='center', **kw)


_orig = Figure.savefig


def _savefig(self, *a, **k):
    try: decorate(self)
    except Exception as e: print('geoframe skipped:', e)
    return _orig(self, *a, **k)


def install():
    Figure.savefig = _savefig
