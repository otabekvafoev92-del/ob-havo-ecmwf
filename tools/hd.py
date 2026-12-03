"""Full HD drawing for the PIL videos: the layout is written for 1280×720 and drawn at ×1.5 (1920×1080) with real, sharp text (not an enlarged small picture)."""
from PIL import Image, ImageDraw, ImageFont
import pathlib
K = 1.5
FONTS = pathlib.Path(__file__).resolve().parents[1] / 'prob' / 'fonts'


def font(name, size): return ImageFont.truetype(str(FONTS / f'GolosText-{name}.ttf'), int(round(size * K)))


def canvas(w, h, color): return Image.new('RGB', (int(w * K), int(h * K)), color)


class SG:
    """ImageDraw on a ×K canvas, called with the 1280×720 layout's numbers."""
    def __init__(self, im): self._image = im; self.d = ImageDraw.Draw(im)
    def _b(self, b): return tuple(v * K for v in b)
    def text(self, xy, t, font=None, fill=None): self.d.text((xy[0] * K, xy[1] * K), t, font=font, fill=fill)
    def textlength(self, t, font=None): return self.d.textlength(t, font=font) / K
    def rectangle(self, b, fill=None, outline=None, width=1): self.d.rectangle(self._b(b), fill=fill, outline=outline, width=max(1, int(width * K)) if outline else width)
    def rounded_rectangle(self, b, r, fill=None, outline=None, width=1): self.d.rounded_rectangle(self._b(b), r * K, fill=fill, outline=outline, width=max(1, int(width * K)))
    def ellipse(self, b, fill=None, outline=None, width=1): self.d.ellipse(self._b(b), fill=fill, outline=outline, width=max(1, int(width * K)))
    def line(self, pts, fill=None, width=1, joint=None):
        p = [(a * K, b * K) for a, b in pts] if pts and hasattr(pts[0], '__len__') else [v * K for v in pts]
        self.d.line(p, fill=fill, width=max(1, int(round(width * K))), joint=joint)
    def polygon(self, pts, fill=None, outline=None): self.d.polygon([(a * K, b * K) for a, b in pts], fill=fill, outline=outline)
