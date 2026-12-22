"""The Osmon brand «Горизонт» (chosen by the owner, 22.12.2026): the sun rising over two waves of the sky.
Draws assets/brand/horizon/: mark.png (the sun and the waves, transparent), avatar_channel.png, avatar_bot.png (navy circles with «osmon»; the bot with a speech bubble),
seal.png (the round stamp: OSMON OB HAVO / @osmon_obhavo, double blue ring) — for the videos, the photos and Telegram.

    python tools/brand_horizon.py
"""
import math, os
import cairocffi as cairo

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'brand', 'horizon')
NAVY, SUN, SKY, BLUE, RING = (0.055, 0.153, 0.278), (0.976, 0.694, 0.227), (0.31, 0.70, 0.965), (0.118, 0.498, 0.941), (0.165, 0.475, 0.886)


def font(c, s, w=cairo.FONT_WEIGHT_BOLD): c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, w); c.set_font_size(s)


def mark(c, cx, cy, s):
    """the sun (a half disc on the horizon) and two waves under it; s = the width"""
    c.save(); c.new_path(); c.translate(cx, cy)
    c.set_source_rgb(*SUN); c.arc(0, -0.02 * s, 0.25 * s, math.pi, 2 * math.pi); c.close_path(); c.fill()
    def wave(y, w, th, col):   # a bow: thick in the middle, pointed at both ends (the horizon's curve)
        c.new_path(); c.set_source_rgb(*col); h = 0.11 * s
        c.move_to(-w / 2, y + h); c.curve_to(-w / 4, y - h * 0.35, w / 4, y - h * 0.35, w / 2, y + h)
        c.curve_to(w / 4, y + th - h * 0.1, -w / 4, y + th - h * 0.1, -w / 2, y + h); c.close_path(); c.fill()
    wave(0.04 * s, 0.98 * s, 0.11 * s, SKY); wave(0.19 * s, 0.76 * s, 0.11 * s, BLUE)
    c.restore()


def arc_text(c, txt, cx, cy, r, mid, inside=False, sp=1.08):
    ws = [c.text_extents(ch)[4] * sp for ch in txt]; ang = sum(ws) / r; a = mid - ang / 2 if not inside else mid + ang / 2
    for ch, w in zip(txt, ws):
        da = w / r; am = a + da / 2 if not inside else a - da / 2
        c.save(); c.translate(cx + r * math.cos(am), cy + r * math.sin(am)); c.rotate(am + math.pi / 2 if not inside else am - math.pi / 2)
        e = c.text_extents(ch); c.move_to(-e[4] / 2, 0); c.show_text(ch); c.restore(); a = a + da if not inside else a - da


def surf(S): s = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S); return s, cairo.Context(s)


def main():
    os.makedirs(OUT, exist_ok=True)
    s, c = surf(1024); mark(c, 512, 560, 900); s.write_to_png(os.path.join(OUT, 'mark.png'))
    for name, bot in (('avatar_channel.png', False), ('avatar_bot.png', True)):
        s, c = surf(1024); c.set_source_rgb(*NAVY); c.arc(512, 512, 512, 0, 2 * math.pi); c.fill(); mark(c, 512, 370, 640)
        font(c, 190); c.set_source_rgb(1, 1, 1); e = c.text_extents('osmon'); c.move_to(512 - e[4] / 2 - e[0], 760); c.show_text('osmon')
        if bot:   # the bot: a small speech bubble at the lower right
            c.set_source_rgb(1, 1, 1); c.arc(840, 840, 112, 0, 2 * math.pi); c.fill(); c.set_source_rgb(*SKY); c.arc(840, 832, 82, 0, 2 * math.pi); c.fill()
            c.move_to(785, 880); c.line_to(770, 945); c.line_to(830, 900); c.close_path(); c.fill()
        s.write_to_png(os.path.join(OUT, name))
    s, c = surf(1024); cx = cy = 512
    c.set_source_rgb(1, 1, 1); c.arc(cx, cy, 500, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*RING); c.set_line_width(16); c.arc(cx, cy, 488, 0, 2 * math.pi); c.stroke(); c.set_line_width(5); c.arc(cx, cy, 455, 0, 2 * math.pi); c.stroke()
    c.set_source_rgb(*NAVY); font(c, 92); arc_text(c, 'OSMON OB HAVO', cx, cy, 368, -math.pi / 2)
    font(c, 72); arc_text(c, '@osmon_obhavo', cx, cy, 410, math.pi / 2, inside=True, sp=1.02)
    mark(c, cx, cy + 10, 540); s.write_to_png(os.path.join(OUT, 'seal.png'))


if __name__ == '__main__':
    main()
