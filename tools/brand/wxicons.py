"""Osmon weather icons — one vector set (cairo) for every product: sun, moon, clouds, rain, snow, sleet, fog, thunder, wind.
  draw(ctx, kind, cx, cy, size)   kind ∈ KINDS;  size = the icon's box (px).
  python wxicons.py sheet.png  → a contact sheet of all kinds on navy and on white."""
import math
import cairocffi as cairo

GOLD = (0.98, 0.74, 0.24); GOLD2 = (1.0, 0.86, 0.45); ORANGE = (0.96, 0.58, 0.16)
MOON = (0.93, 0.91, 0.80); MOON2 = (0.80, 0.78, 0.66)
CL = (0.93, 0.95, 0.98); CL2 = (0.78, 0.83, 0.90); DARK = (0.62, 0.68, 0.77); DARK2 = (0.45, 0.51, 0.60)
RAIN = (0.29, 0.63, 0.98); SNOW = (0.80, 0.90, 1.0); BOLT = (1.0, 0.80, 0.20)

KINDS = ['clear_day', 'clear_night', 'few_day', 'few_night', 'partly_day', 'partly_night', 'cloudy', 'overcast',
         'rain_light', 'rain', 'snow_light', 'snow', 'sleet', 'fog', 'thunder', 'wind']


def _grad(ctx, x0, y0, x1, y1, c0, c1):
    g = cairo.LinearGradient(x0, y0, x1, y1); g.add_color_stop_rgb(0, *c0); g.add_color_stop_rgb(1, *c1); return g


def sun(ctx, cx, cy, r):
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(r * 0.16); ctx.set_source_rgb(*GOLD)
    for k in range(8):
        a = k * math.pi / 4
        ctx.move_to(cx + math.cos(a) * r * 1.32, cy + math.sin(a) * r * 1.32); ctx.line_to(cx + math.cos(a) * r * 1.62, cy + math.sin(a) * r * 1.62); ctx.stroke()
    g = cairo.RadialGradient(cx - r * 0.3, cy - r * 0.3, r * 0.1, cx, cy, r); g.add_color_stop_rgb(0, *GOLD2); g.add_color_stop_rgb(1, *ORANGE)
    ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill(); ctx.restore()


def moon(ctx, cx, cy, r):
    ctx.save(); ctx.push_group()
    ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.set_source(_grad(ctx, cx - r, cy - r, cx + r, cy + r, MOON, MOON2)); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_CLEAR); ctx.arc(cx + r * 0.55, cy - r * 0.35, r * 0.85, 0, 2 * math.pi); ctx.fill()
    ctx.pop_group_to_source(); ctx.paint(); ctx.restore()


def cloud(ctx, cx, cy, w, dark=False, alpha=1.0):
    """a soft cloud: flat base, three bumps; w = width"""
    h = w * 0.36; b = cy + h / 2; l = cx - w / 2; r = cx + w / 2
    ctx.save(); ctx.new_path()
    rr = h * 0.5
    ctx.move_to(l + rr, b)
    ctx.arc(l + rr, b - rr, rr, math.pi / 2, math.pi * 1.5)                          # left end
    ctx.arc(cx - w * 0.12, b - h * 0.95, w * 0.22, math.pi * 1.05, math.pi * 1.85)    # middle-left bump
    ctx.arc(cx + w * 0.17, b - h * 0.78, w * 0.18, math.pi * 1.25, math.pi * 1.95)    # right bump
    ctx.arc(r - rr, b - rr, rr, math.pi * 1.5, math.pi / 2)                           # right end
    ctx.close_path()
    c0, c1 = (DARK, DARK2) if dark else (CL, CL2)
    ctx.push_group(); ctx.set_source(_grad(ctx, cx, b - h * 1.6, cx, b, c0, c1)); ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.35 if not dark else 0.15); ctx.set_line_width(w * 0.012); ctx.stroke()
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha); ctx.restore()


def drops(ctx, cx, top, w, n, color=RAIN, ln=0.22):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * 0.06); ctx.set_source_rgb(*color)
    for k in range(n):
        x = cx + (k - (n - 1) / 2) * w * 0.24
        ctx.move_to(x, top); ctx.line_to(x - w * 0.06, top + w * ln); ctx.stroke()
    ctx.restore()


def flakes(ctx, cx, top, w, n):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * 0.028); ctx.set_source_rgb(*SNOW)
    for k in range(n):
        x = cx + (k - (n - 1) / 2) * w * 0.26; y = top + w * 0.11 + (w * 0.05 if k % 2 else 0); s = w * 0.08
        for a in range(3):
            t = a * math.pi / 3; ctx.move_to(x - math.cos(t) * s, y - math.sin(t) * s); ctx.line_to(x + math.cos(t) * s, y + math.sin(t) * s); ctx.stroke()
    ctx.restore()


def fog(ctx, cx, cy, w):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * 0.07)
    for k, (dx, ww, a) in enumerate([(0, 0.78, 0.95), (-0.08, 0.62, 0.8), (0.07, 0.70, 0.65)]):
        y = cy + (k - 1) * w * 0.17; ctx.set_source_rgba(*CL, a)
        ctx.move_to(cx + dx * w - ww * w / 2, y); ctx.line_to(cx + dx * w + ww * w / 2, y); ctx.stroke()
    ctx.restore()


def wind(ctx, cx, cy, w):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * 0.06); ctx.set_source_rgb(*CL)
    for y, ln, rr, up in ((-0.16, 0.55, 0.11, True), (0.02, 0.72, 0.13, True), (0.2, 0.45, 0.09, False)):
        yy = cy + y * w; x0 = cx - w * 0.4; x1 = x0 + ln * w; R = rr * w
        ctx.move_to(x0, yy); ctx.line_to(x1, yy)
        if up: ctx.arc_negative(x1, yy - R, R, math.pi / 2, -math.pi * 0.6)
        else: ctx.arc(x1, yy + R, R, -math.pi / 2, math.pi * 0.6)
        ctx.stroke()
    ctx.restore()


def bolt(ctx, cx, top, w):
    ctx.save(); s = w * 0.3
    ctx.move_to(cx + s * 0.15, top); ctx.line_to(cx - s * 0.35, top + s * 0.62); ctx.line_to(cx + s * 0.02, top + s * 0.62)
    ctx.line_to(cx - s * 0.18, top + s * 1.2); ctx.line_to(cx + s * 0.42, top + s * 0.45); ctx.line_to(cx + s * 0.05, top + s * 0.45); ctx.line_to(cx + s * 0.3, top)
    ctx.close_path(); ctx.set_source_rgb(*BOLT); ctx.fill(); ctx.restore()


def draw(ctx, kind, cx, cy, size):
    S = size
    if kind == 'clear_day': sun(ctx, cx, cy, S * 0.27); return
    if kind == 'clear_night': moon(ctx, cx, cy, S * 0.34); return
    if kind in ('few_day', 'partly_day', 'few_night', 'partly_night'):
        night = kind.endswith('night'); few = kind.startswith('few')
        (moon if night else sun)(ctx, cx - S * 0.12, cy - S * 0.12, S * (0.26 if night else 0.2))
        w = S * (0.62 if few else 0.78); cloud(ctx, cx + S * 0.08, cy + S * 0.12, w); return
    if kind == 'cloudy': cloud(ctx, cx + S * 0.14, cy - S * 0.08, S * 0.55, dark=True); cloud(ctx, cx - S * 0.04, cy + S * 0.08, S * 0.82); return
    if kind == 'overcast': cloud(ctx, cx + S * 0.1, cy - S * 0.1, S * 0.6, dark=True); cloud(ctx, cx - S * 0.03, cy + S * 0.06, S * 0.85, dark=True); return
    if kind == 'fog': cloud(ctx, cx, cy - S * 0.12, S * 0.7, alpha=0.9); fog(ctx, cx, cy + S * 0.22, S * 0.8); return
    if kind == 'wind': wind(ctx, cx, cy, S * 0.85); return
    dark = kind in ('rain', 'snow', 'thunder', 'sleet')
    cy0 = cy - S * 0.12; cloud(ctx, cx, cy0, S * 0.84, dark=dark); top = cy0 + S * 0.2
    if kind == 'rain_light': drops(ctx, cx, top, S, 2)
    elif kind == 'rain': drops(ctx, cx, top, S, 3)
    elif kind == 'snow_light': flakes(ctx, cx, top, S, 2)
    elif kind == 'snow': flakes(ctx, cx, top, S, 3)
    elif kind == 'sleet': drops(ctx, cx - S * 0.13, top, S, 1); flakes(ctx, cx + S * 0.13, top, S, 1); drops(ctx, cx + S * 0.0, top + S * 0.05, S, 1, ln=0.16)
    elif kind == 'thunder': bolt(ctx, cx, top - S * 0.02, S); drops(ctx, cx + S * 0.05, top + S * 0.04, S * 1.0, 2, ln=0.14)


def kind_of(cloud_pct, precip_mm, snow_mm, night=False, fogv=False, hours=24):
    """the icon for a period: cloud cover %, precipitation (mm), its snow part (mm), fog flag; light/heavy by intensity per hour"""
    if fogv: return 'fog'
    if precip_mm >= 0.3:
        inten = precip_mm / max(hours, 1)
        if snow_mm >= 0.7 * precip_mm: return 'snow' if inten >= 0.15 else 'snow_light'
        if snow_mm >= 0.2 * precip_mm: return 'sleet'
        return 'rain' if inten >= 0.25 else 'rain_light'
    sfx = '_night' if night else '_day'
    if cloud_pct < 15: return 'clear' + sfx
    if cloud_pct < 40: return 'few' + sfx
    if cloud_pct < 70: return 'partly' + sfx
    return 'cloudy' if cloud_pct < 90 else 'overcast'


if __name__ == '__main__':
    import sys
    n = len(KINDS); c = 8; S = 150; W = c * S; H = 2 * ((n + c - 1) // c) * S
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    ctx.set_source_rgb(0.08, 0.14, 0.23); ctx.rectangle(0, 0, W, H / 2); ctx.fill(); ctx.set_source_rgb(0.96, 0.965, 0.975); ctx.rectangle(0, H / 2, W, H / 2); ctx.fill()
    for half in (0, 1):
        for i, k in enumerate(KINDS):
            r, q = divmod(i, c); draw(ctx, k, q * S + S / 2, half * H / 2 + r * S + S / 2, S * 0.8)
    surf.write_to_png(sys.argv[1] if len(sys.argv) > 1 else 'sheet.png')
