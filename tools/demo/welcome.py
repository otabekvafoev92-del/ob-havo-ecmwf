"""Osmon · the /start banner (1280×640): the «Horizon» mark, the name, one line in each language. → assets/brand/welcome.png"""
import pathlib, sys
import cairocffi as cairo

ROOT = pathlib.Path(__file__).resolve().parents[2]
W, H = 1280, 640
S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(S)
g = cairo.LinearGradient(0, 0, W, H); g.add_color_stop_rgb(0, 0.055, 0.105, 0.20); g.add_color_stop_rgb(1, 0.10, 0.20, 0.36); c.set_source(g); c.paint()
for i, a in enumerate((0.05, 0.035, 0.02)):   # soft horizon arcs
    c.arc(W * 0.78, H * 1.55, 520 + i * 140, 3.14, 6.28); c.set_source_rgba(1.0, 0.82, 0.55, a); c.set_line_width(70); c.stroke()
m = cairo.ImageSurface.create_from_png(str(ROOT / 'assets/brand/horizon/mark.png'))
c.save(); c.translate(90, 150); c.scale(300 / m.get_width(), 300 / m.get_height()); c.set_source_surface(m, 0, 0); c.paint(); c.restore()
def t(s, x, y, size, bold=False, rgb=(1, 1, 1)):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); c.move_to(x, y); c.set_source_rgb(*rgb); c.show_text(s)
t('osmon', 440, 270, 120, True)
t('ob-havo', 446, 340, 56, False, (1.0, 0.82, 0.61))
t('Ob-havo prognozlari: video, xaritalar, tumanlar bo‘yicha', 446, 430, 30, False, (0.86, 0.90, 0.96))
t('Прогнозы погоды: видео, карты, прогноз по районам', 446, 474, 30, False, (0.86, 0.90, 0.96))
t('ECMWF IFS 0,1° · @osmon_obhavo', 446, 548, 26, True, (0.62, 0.72, 0.86))
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'assets/brand/welcome.png'
S.write_to_png(str(out)); print(out)
