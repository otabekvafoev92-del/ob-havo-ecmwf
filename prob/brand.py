"""The channel's mark (the sun and two open rings of the sky, the logo of @osmon_obhavo) drawn left of a video's or map's signature."""
import matplotlib.patches as mp


def brand(target, x, y, s, **kw):
    """Draw text `s` like target.text(x, y, s, **kw) and the Osmon mark just left of it (same height as the text, a little taller).
    target: an Axes or a Figure. Returns the text."""
    fig = target.figure if hasattr(target, 'transAxes') and target.figure is not None else target
    if '@osmon_obhavo' in s:
        return _stamp(target, fig, x, y, s, **kw)
    t = target.text(x, y, s, **kw)
    try:
        bb = t.get_window_extent(fig.canvas.get_renderer())
        h = bb.height * 1.55; yc = (bb.y0 + bb.y1) / 2
        x1 = (bb.x0 if kw.get('ha', 'left') != 'left' or True else bb.x0) - h * 0.3
        W, H = fig.bbox.width, fig.bbox.height
        a = fig.add_axes([(x1 - h) / W, (yc - h / 2) / H, h / W, h / H]); a.set_xlim(0, 100); a.set_ylim(0, 100); a.axis('off')
        a.set_zorder((kw.get('zorder') or 9) + 1); a.patch.set_alpha(0)
        ink = kw.get('color', '#8a96a3'); lw = h * 0.09 * 72 / fig.dpi
        for r in (22, 40):  # the gap faces up and to the right, like the logo
            a.add_patch(mp.Arc((50, 50), 2 * r, 2 * r, theta1=75, theta2=375, lw=lw, color=ink, capstyle='round'))
        a.add_patch(mp.Circle((50, 50), 10, color='#FFB020', lw=0))
    except Exception:
        pass
    return t


_ASSETS = {}


def _asset(name):
    """a picture from assets/brand (cached); None when it is missing"""
    if name not in _ASSETS:
        import os
        try:
            import matplotlib.image as mi; _ASSETS[name] = mi.imread(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'brand', name))
        except Exception: _ASSETS[name] = None
    return _ASSETS[name]


def seal(fig, cx, cy, size, zorder=40, alpha=0.96):
    """the Osmon seal (round stamp «OSMON · OB-HAVO / ECMWF · @osmon_obhavo»), centred at figure coordinates, `size` px across"""
    img = _asset('seal.png')
    if img is None: return None
    W, H = fig.bbox.width, fig.bbox.height
    a = fig.add_axes([cx - size / 2 / W, cy - size / 2 / H, size / W, size / H]); a.axis('off'); a.set_zorder(zorder); a.patch.set_alpha(0)
    a.imshow(img, extent=(0, 1, 0, 1), interpolation='lanczos', alpha=alpha); return a


def mark(fig, cx, cy, size, ink='#ffffff', rings=(22, 40), zorder=30):
    """The Osmon mark centred at figure coordinates (cx, cy), `size` pixels across: open rings in `ink`, the amber sun in the middle."""
    W, H = fig.bbox.width, fig.bbox.height
    a = fig.add_axes([cx - size / 2 / W, cy - size / 2 / H, size / W, size / H]); a.set_xlim(0, 100); a.set_ylim(0, 100); a.axis('off')
    a.set_zorder(zorder); a.patch.set_alpha(0)
    img = _asset('mark.png')
    if img is not None:   # 21.12.2026: the new Osmon mark «Halqa» — a ring from dawn to night with the sun (assets/brand/mark.png)
        a.imshow(img, extent=(0, 100, 0, 100), interpolation='lanczos'); return a
    lw = size * (0.09 if len(rings) == 2 else 0.07) * 72 / fig.dpi
    for r in rings:
        a.add_patch(mp.Arc((50, 50), 2 * r, 2 * r, theta1=75, theta2=375, lw=lw, color=ink, capstyle='round'))
    a.add_patch(mp.Circle((50, 50), 10 if len(rings) == 2 else 9, color='#FFB020', lw=0))
    return a


def _stamp(target, fig, x, y, s, **kw):
    """The signature as a dark glass pill: the Osmon mark, then «@osmon_obhavo · @ObHavo_ECMWF_bot» in white; whatever stood before «Bot - @…» (the source line) stays as quiet text left of the pill."""
    pre = s.split('Bot - @')[0].strip(' ·').strip()
    fs = float(kw.get('fontsize', 7)) * 1.45
    ha = kw.get('ha', 'left'); va = kw.get('va', 'center')
    t = target.text(x, y, '\u2003\u2003\u2002@osmon_obhavo  ·  @ObHavo_ECMWF_bot', fontsize=fs, color='#ffffff', fontweight='semibold', ha=ha, va=va,
                    transform=kw.get('transform', target.transAxes if hasattr(target, 'transAxes') and 'transform' not in kw else getattr(target, 'transFigure', None)), zorder=(kw.get('zorder') or 9) + 1)
    try:
        r = fig.canvas.get_renderer(); bb = t.get_window_extent(r); W, H = fig.bbox.width, fig.bbox.height
        pad = fs * fig.dpi / 72 * 0.55; h = bb.height + 2 * pad * 0.8
        t.set_bbox(dict(boxstyle='round,pad=0.55,rounding_size=1.0', fc='#0c1424', ec='#3b4a66', lw=0.6, alpha=0.9))
        yc = (bb.y0 + bb.y1) / 2; ms = bb.height * 1.5
        mark(fig, (bb.x0 + ms * 0.55) / W, yc / H, ms, ink='#ffffff', zorder=(kw.get('zorder') or 9) + 3)
        if pre:
            fig.text((bb.x0 - pad * 1.6) / W, yc / H, pre, fontsize=float(kw.get('fontsize', 7)), color=kw.get('color', '#8a96a3'), ha='right', va='center', zorder=(kw.get('zorder') or 9))
    except Exception:
        pass
    return t


_CSURF = {}


def cairo_png(c, cairo, name, cx, cy, size, alpha=1.0):
    """21.12.2026 (the owner: the logo and the seal on every video): an assets/brand picture painted with cairo, centred at (cx, cy), `size` px across.
    `cairo` is the module the caller draws with (cairocffi or pycairo: their surfaces do not mix)."""
    import os
    key = (cairo.__name__, name)
    if key not in _CSURF:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'brand', name)
        try: _CSURF[key] = cairo.ImageSurface.create_from_png(p)
        except Exception: _CSURF[key] = None
    s = _CSURF[key]
    if s is None: return False
    k = size / max(s.get_width(), 1); c.save(); c.translate(cx - size / 2, cy - size / 2); c.scale(k, k)
    c.set_source_surface(s, 0, 0)
    try: c.get_source().set_filter(cairo.FILTER_BEST)
    except Exception: pass
    c.paint_with_alpha(alpha); c.restore(); return True
