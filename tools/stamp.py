"""The Osmon stamp for pictures made with PIL: a dark glass pill with the mark and «@osmon_obhavo · @ObHavo_ECMWF_bot» (same look as prob/brand.py)."""
from PIL import Image, ImageDraw, ImageFont
import pathlib
FONTS = pathlib.Path(__file__).resolve().parents[1] / 'prob' / 'fonts'


def stamp(im, margin=24, size=20):
    """Draws the pill at the bottom-right of the PIL image `im` (in place) and returns it."""
    W, H = im.size; f = ImageFont.truetype(str(FONTS / 'GolosText-SemiBold.ttf'), size); d = ImageDraw.Draw(im)
    t = '@osmon_obhavo  ·  @ObHavo_ECMWF_bot'; tw = d.textlength(t, font=f); ms = int(size * 1.7); pad = int(size * 0.7)
    w = pad + ms + int(size * 0.5) + tw + pad; h = ms + int(size * 0.5); x1, y1 = W - margin, H - margin; x0, y0 = x1 - w, y1 - h
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(ov).rounded_rectangle((x0, y0, x1, y1), h // 2, fill=(12, 20, 36, 230), outline=(59, 74, 102, 255), width=1)
    base = im.convert('RGBA'); base.alpha_composite(ov); S4 = 4; m = Image.new('RGBA', (ms * S4, ms * S4), (0, 0, 0, 0)); g = ImageDraw.Draw(m); c = ms * S4 / 2
    for r in (.22, .40): R = r * ms * S4; g.arc((c - R, c - R, c + R, c + R), 75, 375, fill=(255, 255, 255, 255), width=int(ms * S4 * .09))
    R = .10 * ms * S4; g.ellipse((c - R, c - R, c + R, c + R), fill=(255, 176, 32, 255)); m = m.resize((ms, ms), Image.LANCZOS)
    base.paste(m, (int(x0 + pad * 0.6), int(y0 + (h - ms) / 2)), m)
    ImageDraw.Draw(base).text((x0 + pad * 0.6 + ms + size * 0.5, y0 + (h - size * 1.25) / 2), t, font=f, fill=(255, 255, 255, 255))
    im.paste(base.convert('RGB')); return im


def foot(im, text, color=(146, 163, 188), size=13, x=40, maxw=690, bottom=22):
    """The quiet note at the bottom-left, wrapped in lines no wider than maxw (the stamp stands to its right)."""
    d = ImageDraw.Draw(im); f = ImageFont.truetype(str(FONTS / 'GolosText-Regular.ttf'), size); lines, cur = [], ''
    for w in text.split():
        if d.textlength((cur + ' ' + w).strip(), font=f) > maxw and cur: lines.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    lines.append(cur); y = im.size[1] - bottom - len(lines) * (size + 4)
    for l in lines: d.text((x, y), l, font=f, fill=color); y += size + 4
