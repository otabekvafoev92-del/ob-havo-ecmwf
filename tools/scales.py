#!/usr/bin/env python3
"""The colour scales of the Osmon radars on one card (20.12.2026): precipitation (rain / snow), temperature, wind, pressure.
The colours are taken from radar_video.py itself, so the card and the videos always agree.
  python tools/scales.py out.png [--lang ru|uz|en]"""
import sys, argparse
sys.path.insert(0, 'tools')
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import radar_video as R

TX = {
    'ru': dict(title='Цвета на картах Osmon', sub='Одни и те же цвета во всех видео: радар, температура, ветер, давление',
               p='Осадки за 3 часа, мм', rain='дождь', snow='снег', t='Температура воздуха, °C (шаг 4°)', w='Ветер, м/с',
               wn=['штиль', 'слабый', '', 'умеренный', '', 'свежий', '', 'сильный', '', 'шторм'], pr='Давление на уровне моря, гПа',
               lo='Н — циклон: тучи, осадки, ветер', hi='В — антициклон: ясно, мороз ночью, туман'),
    'uz': dict(title='Osmon xaritalaridagi ranglar', sub='Barcha videolarda bir xil ranglar: radar, harorat, shamol, bosim',
               p='3 soatlik yog‘in, mm', rain='yomg‘ir', snow='qor', t='Havo harorati, °C (4° qadam)', w='Shamol, m/s',
               wn=['shtil', 'kuchsiz', '', 'o‘rtacha', '', 'tetik', '', 'kuchli', '', 'bo‘ron'], pr='Dengiz sathidagi bosim, gPa',
               lo='P — siklon: bulut, yog‘in, shamol', hi='Y — antisiklon: ochiq, kechasi sovuq, tuman'),
    'en': dict(title='Colours on the Osmon maps', sub='The same colours in every video: radar, temperature, wind, pressure',
               p='Precipitation per 3 hours, mm', rain='rain', snow='snow', t='Air temperature, °C (4° steps)', w='Wind, m/s',
               wn=['calm', 'light', '', 'moderate', '', 'fresh', '', 'strong', '', 'gale'], pr='Sea-level pressure, hPa',
               lo='L — cyclone: clouds, rain or snow, wind', hi='H — anticyclone: clear, frosty nights, fog'),
}
INK = '#14233a'; MUT = '#5a6b80'


def classes(ax, y, cols, edges, label, fmt=str, names=None):
    n = len(cols); w = 0.92 / n
    ax.text(0.04, y + 0.075, label, fontsize=17, fontweight='bold', color=INK, va='bottom')
    for i, c in enumerate(cols):
        ax.add_patch(Rectangle((0.04 + i * w, y), w - 0.004, 0.06, fc=c, ec='white', lw=1.5))
        if names and names[i]: ax.text(0.04 + (i + 0.5) * w, y + 0.03, names[i], fontsize=10.5, color='white' if i >= len(cols) // 2 else INK, ha='center', va='center', fontweight='bold')
    for i, e in enumerate(edges): ax.text(0.04 + i * w, y - 0.012, fmt(e), fontsize=11.5, color=MUT, ha='center', va='top')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--lang', default='ru'); a = ap.parse_args(); X = TX[a.lang]
    F = plt.figure(figsize=(10.8, 13.5), dpi=100); F.patch.set_facecolor('#f6f8fb')
    ax = F.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')
    ax.text(0.04, 0.955, X['title'], fontsize=30, fontweight='bold', color=INK, va='center')
    ax.text(0.04, 0.918, X['sub'], fontsize=14, color=MUT, va='center')
    hx = lambda c: c[:7]   # the solid colour (the map lays the transparent ones over the land)
    fm = lambda v: ('%g' % v)
    classes(ax, 0.79, [hx(c) for c in R.RAIN_C], R.P_LEV, f"{X['p']} · {X['rain']}", fm)
    classes(ax, 0.66, [hx(c) for c in R.SNOW_C], R.P_LEV, f"{X['p']} · {X['snow']}", fm)
    tc = R.t_classes(); cols = [matplotlib.colors.to_hex(c) for c in tc[1:-1]]
    classes(ax, 0.53, cols, R.TE, X['t'], lambda v: ('+%d' % v if v > 0 else '%d' % v) if v % 8 == 0 else '')
    classes(ax, 0.40, R.W_C[:-1], R.W_LEV, X['w'], str, X['wn'])
    # pressure: a smooth bar and the two centres
    ax.text(0.04, 0.345, X['pr'], fontsize=17, fontweight='bold', color=INK, va='bottom')
    ax.imshow(np.linspace(0, 1, 512)[None, :], cmap=R.P_CMAP, aspect='auto', extent=(0.04, 0.96, 0.27, 0.33), zorder=1)
    for v in range(980, 1051, 10): ax.text(0.04 + 0.92 * (v - 980) / 70, 0.258, str(v), fontsize=11.5, color=MUT, ha='center', va='top')
    for k, (ch, col, txt) in enumerate(((X['lo'][0], '#d23a3a', X['lo']), (X['hi'][0], '#2f62d9', X['hi']))):
        y = 0.18 - k * 0.07
        ax.text(0.075, y, ch, fontsize=22, fontweight='bold', color='white', ha='center', va='center', bbox=dict(boxstyle='circle,pad=0.3', fc=col, ec='white', lw=2.4))
        ax.text(0.12, y, txt[4:], fontsize=16, color=INK, va='center')
    ax.text(0.04, 0.03, 'osmon · ECMWF', fontsize=13, color=MUT, va='center')
    F.savefig(a.out, dpi=100); print('done', a.out)


if __name__ == '__main__':
    main()
