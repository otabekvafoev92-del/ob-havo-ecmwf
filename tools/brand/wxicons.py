"""Osmon weather icons — one vector set (cairo) for every product, in two contrast versions: theme='dark' (navy backgrounds) and theme='light'.
  draw(ctx, kind, cx, cy, size, theme='dark')   kind ∈ KINDS;  size = the icon's box (px)
  kind_of(...) picks the kind from model values.
  python wxicons.py sheet.png  → a contact sheet: all kinds on navy and on white, with names."""
import math
import cairocffi as cairo

PAL = {
    'dark': dict(cl=(0.94, 0.96, 0.99), cl2=(0.76, 0.82, 0.90), dk=(0.62, 0.68, 0.78), dk2=(0.44, 0.50, 0.60), rim=(1, 1, 1, 0.35),
                 rain=(0.33, 0.66, 1.0), snow=(0.86, 0.93, 1.0), ice=(0.62, 0.90, 1.0), fog=(0.90, 0.93, 0.97), line=(0.94, 0.96, 0.99)),
    'light': dict(cl=(0.86, 0.90, 0.95), cl2=(0.66, 0.73, 0.82), dk=(0.55, 0.61, 0.70), dk2=(0.36, 0.42, 0.52), rim=(0.30, 0.38, 0.50, 0.55),
                  rain=(0.13, 0.45, 0.88), snow=(0.30, 0.55, 0.85), ice=(0.10, 0.60, 0.80), fog=(0.45, 0.52, 0.62), line=(0.20, 0.30, 0.45)),
}
GOLD = (0.98, 0.74, 0.24); GOLD2 = (1.0, 0.87, 0.48); ORANGE = (0.96, 0.57, 0.15); RAY = (0.98, 0.72, 0.22)
MOON = (0.95, 0.92, 0.80); MOON2 = (0.82, 0.78, 0.64); BOLT = (1.0, 0.80, 0.20)
C = PAL['dark']

KINDS = ['clear_day', 'clear_night', 'few_day', 'few_night', 'partly_day', 'partly_night', 'cloudy', 'overcast',
         'drizzle', 'rain_light', 'rain', 'freezing_rain', 'sleet', 'snow_light', 'snow', 'blizzard',
         'hail', 'thunder', 'haze', 'fog', 'fog_dense', 'freezing_fog', 'wind']
NAMES = {'clear_day': ('Ясно', 'Ochiq havo'), 'clear_night': ('Ясно', 'Ochiq havo'), 'few_day': ('Малооблачно', 'Kam bulutli'), 'few_night': ('Малооблачно', 'Kam bulutli'),
         'partly_day': ('Переменная облачность', 'Qisman bulutli'), 'partly_night': ('Переменная облачность', 'Qisman bulutli'),
         'cloudy': ('Облачно', 'Bulutli'), 'overcast': ('Пасмурно', 'Bulutli'), 'drizzle': ('Морось', 'Mayda yomg‘ir'),
         'rain_light': ('Небольшой дождь', 'Biroz yomg‘ir'), 'rain': ('Дождь', 'Yomg‘ir'), 'freezing_rain': ('Ледяной дождь', 'Muzli yomg‘ir'),
         'sleet': ('Мокрый снег', 'Qor aralash yomg‘ir'), 'snow_light': ('Небольшой снег', 'Biroz qor'), 'snow': ('Снег', 'Qor'), 'blizzard': ('Метель', 'Bo‘ron'),
         'hail': ('Град', 'Do‘l'), 'thunder': ('Гроза', 'Momaqaldiroq'), 'haze': ('Дымка', 'G‘ubor'), 'fog': ('Туман', 'Tuman'),
         'fog_dense': ('Сильный туман', 'Quyuq tuman'), 'freezing_fog': ('Замерзающий туман', 'Muzlovchi tuman'), 'wind': ('Ветер', 'Shamol')}


def _lin(x0, y0, x1, y1, c0, c1):
    g = cairo.LinearGradient(x0, y0, x1, y1); g.add_color_stop_rgb(0, *c0); g.add_color_stop_rgb(1, *c1); return g


def sun(ctx, cx, cy, r, rays=True):
    ctx.save()
    if rays:
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(r * 0.17); ctx.set_source_rgb(*RAY)
        for k in range(8):
            a = k * math.pi / 4 + math.pi / 8
            ctx.move_to(cx + math.cos(a) * r * 1.34, cy + math.sin(a) * r * 1.34); ctx.line_to(cx + math.cos(a) * r * 1.64, cy + math.sin(a) * r * 1.64); ctx.stroke()
    g = cairo.RadialGradient(cx - r * 0.35, cy - r * 0.35, r * 0.1, cx, cy, r * 1.05); g.add_color_stop_rgb(0, *GOLD2); g.add_color_stop_rgb(1, *ORANGE)
    ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill(); ctx.restore()


def moon(ctx, cx, cy, r):
    ctx.save(); ctx.push_group()
    ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.set_source(_lin(cx - r, cy - r, cx + r, cy + r, MOON, MOON2)); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_CLEAR); ctx.arc(cx + r * 0.58, cy - r * 0.38, r * 0.86, 0, 2 * math.pi); ctx.fill()
    ctx.pop_group_to_source(); ctx.paint(); ctx.restore()


def cloud(ctx, cx, cy, w, dark=False, alpha=1.0):
    h = w * 0.36; b = cy + h / 2; l = cx - w / 2; r = cx + w / 2; rr = h * 0.5
    ctx.save(); ctx.new_path(); ctx.move_to(l + rr, b)
    ctx.arc(l + rr, b - rr, rr, math.pi / 2, math.pi * 1.5)
    ctx.arc(cx - w * 0.12, b - h * 0.95, w * 0.22, math.pi * 1.05, math.pi * 1.85)
    ctx.arc(cx + w * 0.17, b - h * 0.78, w * 0.18, math.pi * 1.25, math.pi * 1.95)
    ctx.arc(r - rr, b - rr, rr, math.pi * 1.5, math.pi / 2); ctx.close_path()
    c0, c1 = (C['dk'], C['dk2']) if dark else (C['cl'], C['cl2'])
    ctx.push_group(); ctx.set_source(_lin(cx, b - h * 1.6, cx, b, c0, c1)); ctx.fill_preserve()
    ctx.set_source_rgba(*C['rim']); ctx.set_line_width(max(1.0, w * 0.014)); ctx.stroke()
    ctx.pop_group_to_source(); ctx.paint_with_alpha(alpha); ctx.restore()


def _xs(cx, w, n, gap=0.24): return [cx + (k - (n - 1) / 2) * w * gap for k in range(n)]


def drops(ctx, cx, top, w, n, ln=0.22, width=0.06, color=None):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * width); ctx.set_source_rgb(*(color or C['rain']))
    for x in _xs(cx, w, n): ctx.move_to(x, top); ctx.line_to(x - w * 0.06, top + w * ln); ctx.stroke()
    ctx.restore()


def dots(ctx, cx, top, w, n, color=None, r=0.035):
    ctx.save(); ctx.set_source_rgb(*(color or C['rain']))
    for k, x in enumerate(_xs(cx, w, n, 0.18)):
        for j in range(2): ctx.arc(x - j * w * 0.03, top + w * (0.05 + j * 0.12) + (k % 2) * w * 0.04, w * r, 0, 2 * math.pi); ctx.fill()
    ctx.restore()


def flake(ctx, x, y, s, color=None):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(s * 0.30); ctx.set_source_rgb(*(color or C['snow']))
    for a in range(3):
        t = a * math.pi / 3 + math.pi / 2; ctx.move_to(x - math.cos(t) * s, y - math.sin(t) * s); ctx.line_to(x + math.cos(t) * s, y + math.sin(t) * s); ctx.stroke()
    ctx.restore()


def flakes(ctx, cx, top, w, n):
    for k, x in enumerate(_xs(cx, w, n, 0.26)): flake(ctx, x, top + w * 0.11 + (w * 0.06 if k % 2 else 0), w * 0.085)


def stones(ctx, cx, top, w, n):
    ctx.save()
    for k, x in enumerate(_xs(cx, w, n, 0.22)):
        y = top + w * (0.08 + (k % 2) * 0.08); r = w * 0.055
        g = cairo.RadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r); g.add_color_stop_rgb(0, 1, 1, 1); g.add_color_stop_rgb(1, *C['ice'])
        ctx.arc(x, y, r, 0, 2 * math.pi); ctx.set_source(g); ctx.fill_preserve(); ctx.set_source_rgba(*C['rim']); ctx.set_line_width(w * 0.01); ctx.stroke()
    ctx.restore()


def ice_bar(ctx, cx, y, w):
    """the frozen ground line under freezing precipitation / fog"""
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * 0.05); ctx.set_source_rgb(*C['ice'])
    ctx.move_to(cx - w * 0.36, y); ctx.line_to(cx + w * 0.36, y); ctx.stroke()
    ctx.set_line_width(w * 0.025)
    for x in _xs(cx, w, 4, 0.2): ctx.move_to(x, y + w * 0.02); ctx.line_to(x - w * 0.025, y + w * 0.09); ctx.stroke()
    ctx.restore()


def fog_lines(ctx, cx, cy, w, n=3, alpha=1.0, gap=0.17, width=0.07):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * width)
    spec = [(0, 0.80), (-0.08, 0.62), (0.07, 0.72), (-0.04, 0.56)][:n]
    for k, (dx, ww) in enumerate(spec):
        y = cy + (k - (n - 1) / 2) * w * gap; ctx.set_source_rgba(*C['fog'], alpha * (1 - k * 0.12))
        ctx.move_to(cx + dx * w - ww * w / 2, y); ctx.line_to(cx + dx * w + ww * w / 2, y); ctx.stroke()
    ctx.restore()


def wind_lines(ctx, cx, cy, w, color=None):
    ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * 0.06); ctx.set_source_rgb(*(color or C['line']))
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


def draw(ctx, kind, cx, cy, size, theme='dark'):
    global C
    C = PAL[theme]; S = size
    if kind == 'clear_day': sun(ctx, cx, cy, S * 0.27); return
    if kind == 'clear_night': moon(ctx, cx, cy, S * 0.34); return
    if kind in ('few_day', 'partly_day', 'few_night', 'partly_night'):
        night = kind.endswith('night'); few = kind.startswith('few')
        (moon if night else sun)(ctx, cx - S * 0.12, cy - S * 0.12, S * (0.26 if night else 0.2))
        cloud(ctx, cx + S * 0.08, cy + S * 0.12, S * (0.62 if few else 0.78)); return
    if kind == 'cloudy': cloud(ctx, cx + S * 0.14, cy - S * 0.08, S * 0.55, dark=True); cloud(ctx, cx - S * 0.04, cy + S * 0.08, S * 0.82); return
    if kind == 'overcast': cloud(ctx, cx + S * 0.1, cy - S * 0.1, S * 0.6, dark=True); cloud(ctx, cx - S * 0.03, cy + S * 0.06, S * 0.85, dark=True); return
    if kind == 'haze':
        sun(ctx, cx, cy - S * 0.1, S * 0.2, rays=False); fog_lines(ctx, cx, cy + S * 0.14, S * 0.8, 2, alpha=0.75, gap=0.15, width=0.055); return
    if kind == 'fog': cloud(ctx, cx, cy - S * 0.14, S * 0.7, alpha=0.9); fog_lines(ctx, cx, cy + S * 0.2, S * 0.8); return
    if kind == 'fog_dense': fog_lines(ctx, cx, cy, S * 0.86, 4, gap=0.15, width=0.085); return
    if kind == 'freezing_fog': fog_lines(ctx, cx, cy - S * 0.08, S * 0.8, 3); flake(ctx, cx + S * 0.3, cy + S * 0.26, S * 0.07, C['ice']); ice_bar(ctx, cx - S * 0.06, cy + S * 0.26, S * 0.6); return
    if kind == 'wind': wind_lines(ctx, cx, cy, S * 0.85); return
    dark = kind in ('rain', 'snow', 'thunder', 'sleet', 'blizzard', 'hail', 'freezing_rain')
    cy0 = cy - S * 0.12; cloud(ctx, cx, cy0, S * 0.84, dark=dark); top = cy0 + S * 0.2
    if kind == 'drizzle': dots(ctx, cx, top, S, 3)
    elif kind == 'rain_light': drops(ctx, cx, top, S, 2)
    elif kind == 'rain': drops(ctx, cx, top, S, 3)
    elif kind == 'freezing_rain': drops(ctx, cx, top, S, 3, ln=0.16, color=C['ice']); ice_bar(ctx, cx, top + S * 0.25, S * 0.8)
    elif kind == 'snow_light': flakes(ctx, cx, top, S, 2)
    elif kind == 'snow': flakes(ctx, cx, top, S, 3)
    elif kind == 'blizzard':
        for k, x in enumerate(_xs(cx + S * 0.08, S, 3, 0.2)): flake(ctx, x, top + S * 0.08 + (S * 0.05 if k % 2 else 0), S * 0.07)
        ctx.save(); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(S * 0.045); ctx.set_source_rgb(*C['line'])
        for k, (y, ln) in enumerate(((top + S * 0.06, 0.20), (top + S * 0.2, 0.26))):
            x0 = cx - S * 0.44; ctx.move_to(x0, y); ctx.curve_to(x0 + S * ln * 0.4, y - S * 0.03, x0 + S * ln * 0.7, y + S * 0.03, x0 + S * ln, y); ctx.stroke()
        ctx.restore()
    elif kind == 'sleet': drops(ctx, cx - S * 0.12, top, S, 1); flake(ctx, cx + S * 0.12, top + S * 0.12, S * 0.085); drops(ctx, cx + S * 0.0, top + S * 0.06, S, 1, ln=0.16)
    elif kind == 'hail': stones(ctx, cx, top, S, 3)
    elif kind == 'thunder': bolt(ctx, cx, top - S * 0.02, S); drops(ctx, cx + S * 0.05, top + S * 0.04, S, 2, ln=0.14)


# ECMWF ptype codes: 1 rain, 3 freezing rain, 5 snow, 6 wet snow, 7 mix rain/snow, 8 ice pellets, 12 freezing drizzle
def kind_of(cloud_pct, precip_mm, snow_mm, night=False, hours=24, ptype=None, vis_m=None, t2=None, wind_ms=None):
    """the icon for a period from model values: cloud cover %, precipitation (mm), its snow part (mm), dominant ptype, estimated visibility (m), 2 m temperature, wind"""
    if precip_mm >= 0.3:
        inten = precip_mm / max(hours, 1)
        if ptype in (3, 12): return 'freezing_rain'
        if ptype == 8: return 'hail'
        if snow_mm >= 0.7 * precip_mm:
            if wind_ms is not None and wind_ms >= 12: return 'blizzard'
            return 'snow' if inten >= 0.15 else 'snow_light'
        if snow_mm >= 0.2 * precip_mm or ptype in (6, 7): return 'sleet'
        if inten < 0.08 and (cloud_pct >= 80): return 'drizzle'
        return 'rain' if inten >= 0.25 else 'rain_light'
    if vis_m is not None:
        if vis_m < 200: return 'freezing_fog' if (t2 is not None and t2 < 0) else 'fog_dense'
        if vis_m < 1000: return 'freezing_fog' if (t2 is not None and t2 < 0) else 'fog'
        if vis_m < 5000: return 'haze'
    sfx = '_night' if night else '_day'
    if cloud_pct < 15: return 'clear' + sfx
    if cloud_pct < 40: return 'few' + sfx
    if cloud_pct < 70: return 'partly' + sfx
    return 'cloudy' if cloud_pct < 90 else 'overcast'


if __name__ == '__main__':
    import sys
    n = len(KINDS); c = 8; S = 170; rows = (n + c - 1) // c; W = c * S; H = 2 * rows * S
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    ctx.set_source_rgb(0.07, 0.13, 0.22); ctx.rectangle(0, 0, W, H / 2); ctx.fill(); ctx.set_source_rgb(0.97, 0.975, 0.985); ctx.rectangle(0, H / 2, W, H / 2); ctx.fill()
    ctx.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); ctx.set_font_size(15)
    for half, th in ((0, 'dark'), (1, 'light')):
        for i, k in enumerate(KINDS):
            r, q = divmod(i, c); x = q * S + S / 2; y = half * H / 2 + r * S + S / 2 - 12
            draw(ctx, k, x, y, S * 0.7, th)
            t = NAMES[k][0]; e = ctx.text_extents(t); ctx.set_source_rgb(*((0.75, 0.8, 0.88) if th == 'dark' else (0.3, 0.36, 0.45)))
            ctx.move_to(x - e[4] / 2, y + S * 0.45); ctx.show_text(t)
    surf.write_to_png(sys.argv[1] if len(sys.argv) > 1 else 'sheet.png')
