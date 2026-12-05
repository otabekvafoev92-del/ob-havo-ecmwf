"""The common template of the Osmon Ob Havo videos (matplotlib, 1920×1080): header bar, logo, title, date, source stamp, intro and end cards, export for Telegram.
All numbers come from tools/video_config.py (copied from the «Осадки» reference). A video type supplies only: the layer's title, its data, units, colour scale, legend and what is drawn in the work area.
    fig = new_fig(); header(fig, title, when, sub); ...draw the body...; source(fig); intro(fig, a, t1, t2) / end(fig, l1, l2); fig.savefig(...); export(frames, out)"""
import sys, pathlib, shutil, subprocess
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import video_config as VC
from video_config import BRAND_COLORS as BC

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'prob'))
from brand import brand, mark  # noqa: E402  (the channel's mark: the same drawing as in the reference)

for f in (ROOT / 'prob' / 'fonts').glob('*.ttf'):
    try: matplotlib.font_manager.fontManager.addfont(str(f))
    except Exception: pass
_have = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
FONT = VC.FONT_FAMILY if VC.FONT_FAMILY in _have else 'DejaVu Sans'
plt.rcParams.update({'font.family': FONT})
W, H, DPI = VC.VIDEO_WIDTH, VC.VIDEO_HEIGHT, VC.DPI


def new_fig():
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI); fig.patch.set_facecolor(VC.BACKGROUND_COLOR); return fig


def header(fig, title, when, sub):
    """The navy bar: logo, word, layer title (left); date+time and the time-zone line (right). Identical on every frame of every video."""
    fig.patches.append(Rectangle(VC.HEADER_BOX[:2], VC.HEADER_BOX[2], VC.HEADER_BOX[3], transform=fig.transFigure, fc=BC['navy'], ec='none', zorder=-1))
    mark(fig, *VC.LOGO_POSITION, VC.LOGO_SIZE, ink='#ffffff', rings=(20, 32, 44))
    fig.text(*VC.LOGO_TEXT_POSITION, 'osmon', fontsize=VC.TITLE_SIZE, fontweight='bold', color='#ffffff', va='center')
    fig.text(*VC.TITLE_POSITION, title, fontsize=VC.TITLE_SIZE, fontweight='bold', color='white', va='center')
    fig.text(*VC.DATE_POSITION, when, fontsize=VC.DATE_SIZE, fontweight='bold', color=BC['header_date'], ha='right', va='center')
    fig.text(*VC.SUBDATE_POSITION, sub, fontsize=VC.SUB_SIZE, color=BC['header_sub'], ha='right', va='center')


def source(fig):
    brand(fig, *VC.SOURCE_POSITION, VC.SOURCE_TEXT, ha='right', va='bottom', fontsize=11, color=BC['faint'], zorder=9)


def intro(fig, a, title, sub):
    m = VC.MAP_BOX; I = VC.INTRO_CARD; S = VC.INTRO_SIZES
    fig.patches.append(Rectangle((0, m[1]), 1, m[3], transform=fig.transFigure, fc=VC.BACKGROUND_COLOR, alpha=I['alpha'] * a, ec='none', zorder=30))
    fig.text(*I['brand'], 'osmon', fontsize=S['brand'], fontweight='bold', color=BC['navy'], ha='center', va='center', alpha=a, zorder=31)
    if a > 0.5: mark(fig, I['mark'][0], I['mark'][1], I['mark'][2], ink=BC['navy'], rings=(20, 32, 44), zorder=31)
    fig.text(*I['title'], title, fontsize=S['title'], fontweight='bold', color=BC['ink'], ha='center', va='center', alpha=a, zorder=31)
    fig.text(*I['sub'], sub, fontsize=S['sub'], color=BC['muted'], ha='center', va='center', alpha=a, zorder=31)


def end(fig, line1, line2):
    m = VC.MAP_BOX; E = VC.END_CARD; S = VC.END_SIZES
    fig.patches.append(Rectangle((0, m[1]), 1, m[3], transform=fig.transFigure, fc=VC.BACKGROUND_COLOR, alpha=E['alpha'], ec='none', zorder=30))
    fig.text(*E['brand'], 'osmon', fontsize=S['brand'], fontweight='bold', color=BC['navy'], ha='center', va='center', zorder=31)
    mark(fig, E['mark'][0], E['mark'][1], E['mark'][2], ink=BC['navy'], rings=(20, 32, 44), zorder=31)
    fig.text(*E['line1'], line1, fontsize=S['line1'], fontweight='bold', color=BC['ink'], ha='center', va='center', zorder=31)
    fig.text(*E['line2'], line2, fontsize=S['line2'], color=BC['muted'], ha='center', va='center', zorder=31)


def fit_text(fig, x, y, s, max_w_frac, size, **kw):
    """fig.text that shrinks (then shortens with …) so that it stays inside max_w_frac of the frame width."""
    t = fig.text(x, y, s, fontsize=size, **kw); r = fig.canvas.get_renderer(); lim = max_w_frac * W
    while t.get_window_extent(r).width > lim and size > 9: size -= 0.5; t.set_fontsize(size)
    while t.get_window_extent(r).width > lim and len(s) > 3: s = s[:-2].rstrip(' ,-') + '…'; t.set_text(s)
    return t


def export(frames, out):
    """frames: [(png_path, seconds)]. The ffmpeg line of the reference (encode() in prob15_video.py): fps 30, yuv420p, crf 20 capped 1600k, slow/animation, silent AAC, faststart."""
    out = pathlib.Path(out); d = out.parent; lst = d / '.frames.txt'; Q = VC.VIDEO_BITRATE; T = VC.TELEGRAM_EXPORT_SETTINGS
    lst.write_text(''.join(f"file '{pathlib.Path(p).resolve()}'\nduration {s:.4f}\n" for p, s in frames) + f"file '{pathlib.Path(frames[-1][0]).resolve()}'\n")
    tmp = out.with_name('.' + out.name + '.part.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-f', 'lavfi', '-i', T['silent_audio'], '-map', '0:v', '-map', '1:a',
                    '-vf', f"fps={T['fps']},format={T['pix_fmt']}", '-c:v', VC.VIDEO_CODEC, '-crf', str(Q['crf']), '-maxrate', Q['maxrate'], '-bufsize', Q['bufsize'],
                    '-preset', T['preset'], '-tune', T['tune'], '-c:a', T['audio'], '-b:a', T['audio_bitrate'], '-shortest', '-movflags', T['movflags'], str(tmp)], check=True)
    tmp.replace(out); lst.unlink(); return out
