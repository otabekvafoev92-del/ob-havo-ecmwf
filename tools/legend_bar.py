"""The one legend of every Osmon video and picture (the format of the big weather services):

      Cooler than average        Anomaly (°C)        Warmer than average
    ◄■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■►
     -8   -6   -4   -3   -2   -1   0   +1   +2   +3   +4   +6   +8

the words at the two ends (in the colours of the two ends), the title in the middle, equal boxes in the map's own colours
(or the map's own continuous gradient), the open ends as arrows, the edges under the joints.
Use: from legend_bar import bar; bar(fig, x0, y, w, h, colors=[…], ticks=[…], lo='…', mid='…', hi='…')."""
import numpy as np
import matplotlib
from matplotlib.patches import Rectangle, Polygon, FancyBboxPatch

INK, MUTED = '#14233a', '#2b3a4d'


def bar(fig, x0, y, w, h, colors=None, ticks=(), lo='', mid='', hi='', cmap=None, vmin=None, vmax=None, arrows=True, fs=10.5, box=False, z=10,
        lo_col=None, hi_col=None, fmt=lambda v: f'{v:g}'.replace('-', '−'), card=None):
    """colors: the classes (with arrows the first and the last are the open ends, so len(ticks) == len(colors) - 1);
    or cmap + vmin/vmax: a continuous bar with the ticks at their values. card: (x, y, w, h) of a white card behind it."""
    if card: fig.patches.append(FancyBboxPatch(card[:2], card[2], card[3], boxstyle='round,pad=0,rounding_size=0.006', transform=fig.transFigure, fc='#ffffffee', ec='#14233a1f', lw=1, zorder=z))
    aw = h * 0.9 * fig.get_figheight() / fig.get_figwidth() if arrows else 0  # the arrow's length, in figure x (looks like h)
    if cmap is not None:  # continuous: the gradient of the map, the arrows in the two end colours
        ax = fig.add_axes([x0 + aw, y, w - 2 * aw, h]); ax.set_zorder(z + 1); ax.imshow(np.linspace(0, 1, 512)[None, :], cmap=cmap, aspect='auto', extent=(vmin, vmax, 0, 1)); ax.set_xlim(vmin, vmax); ax.axis('off')
        c0, c1 = cmap(0.0), cmap(1.0)
        if arrows:
            fig.patches.append(Polygon([(x0, y + h / 2), (x0 + aw, y), (x0 + aw, y + h)], closed=True, transform=fig.transFigure, fc=c0, ec='none', zorder=z + 1))
            fig.patches.append(Polygon([(x0 + w, y + h / 2), (x0 + w - aw, y), (x0 + w - aw, y + h)], closed=True, transform=fig.transFigure, fc=c1, ec='none', zorder=z + 1))
        for v in ticks: fig.text(x0 + aw + (w - 2 * aw) * (v - vmin) / (vmax - vmin), y - 0.006, fmt(v), fontsize=fs, color=MUTED, ha='center', va='top', zorder=z + 2)
        lc, hc = lo_col or matplotlib.colors.to_hex(cmap(0.15)), hi_col or matplotlib.colors.to_hex(cmap(0.88))
    else:
        n = len(colors); inner = n - 2 if arrows else n; bw = (w - 2 * aw) / max(inner, 1)
        if arrows:
            fig.patches.append(Polygon([(x0, y + h / 2), (x0 + aw, y), (x0 + aw, y + h)], closed=True, transform=fig.transFigure, fc=colors[0], ec='none', zorder=z + 1))
            fig.patches.append(Polygon([(x0 + w, y + h / 2), (x0 + w - aw, y), (x0 + w - aw, y + h)], closed=True, transform=fig.transFigure, fc=colors[-1], ec='none', zorder=z + 1))
        mids = colors[1:-1] if arrows else colors
        for i, c in enumerate(mids):
            light = sum(matplotlib.colors.to_rgb(c)) > 2.7
            fig.patches.append(Rectangle((x0 + aw + i * bw + 0.0006, y), bw - 0.0012, h, transform=fig.transFigure, fc=c, ec='#14233a1a' if light else 'none', lw=0.6, zorder=z + 1))
        for i, v in enumerate(ticks):  # with arrows: the joints between the end and the boxes, and between the boxes
            fig.text(x0 + aw + (i if arrows else i + 1) * bw, y - 0.006, fmt(v), fontsize=fs, color=MUTED, ha='center', va='top', zorder=z + 2)
        lc, hc = lo_col or colors[1 if len(colors) > 2 else 0], hi_col or colors[-2 if len(colors) > 2 else -1]
    t = y + h + 0.008
    if lo: fig.text(x0, t, lo, fontsize=fs + 1, color=_ink(lc), fontweight='semibold', ha='left', va='bottom', zorder=z + 2)
    if mid: fig.text(x0 + w / 2, t, mid, fontsize=fs + 1.5, color=INK, fontweight='bold', ha='center', va='bottom', zorder=z + 2)
    if hi: fig.text(x0 + w, t, hi, fontsize=fs + 1, color=_ink(hc), fontweight='semibold', ha='right', va='bottom', zorder=z + 2)


def _ink(c):
    """the end words in the colour of their end, but never too pale to read"""
    r, g, b = matplotlib.colors.to_rgb(c); L = 0.299 * r + 0.587 * g + 0.114 * b
    return c if L < 0.62 else matplotlib.colors.to_hex((r * 0.55, g * 0.55, b * 0.55))
