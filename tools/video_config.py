"""ONE place for the look and the export of every Osmon Ob Havo video.
The values are taken from the working reference — the «Осадки» video (tools/prob15_video.py: W,H,DPI, header bar, logo, title, date, legend row, chart row, intro/end cards,
ffmpeg line in encode()) and checked against the real files (ffprobe: 1920×1080, 30 fps, H.264 High yuv420p, ~1.3 Mbit/s, AAC silent track). Change a value here: every video built on
tools/video_template.py follows. The reference generator itself is not touched: its numbers are copied here and a test compares them (tools/test_video_template.py)."""

# ---- frame & export (as in prob15_video.encode) ----
VIDEO_WIDTH, VIDEO_HEIGHT, DPI = 1920, 1080, 100
VIDEO_FPS = 30
VIDEO_CODEC = 'libx264'
VIDEO_BITRATE = dict(crf=20, maxrate='1600k', bufsize='3200k')          # quality-based, capped like the reference
VIDEO_DURATION = (15.0, 80.0)                                           # the range of the existing videos: 15-day card video ~22 s, map videos ~76 s
TELEGRAM_EXPORT_SETTINGS = dict(                                         # ffmpeg line + sendVideo parameters of the reference
    pix_fmt='yuv420p', fps=VIDEO_FPS, preset='slow', tune='animation', audio='aac', audio_bitrate='48k', silent_audio='anullsrc=r=44100:cl=stereo',
    movflags='+faststart', send=dict(supports_streaming=True, width=VIDEO_WIDTH, height=VIDEO_HEIGHT))

# ---- fonts ----
FONT_FAMILY = 'Inter'                                                    # (falls back to DejaVu Sans when Inter is not installed)
TITLE_SIZE, DATE_SIZE, SUB_SIZE, LABEL_SIZE, SMALL_SIZE = 22, 24, 14, 13, 10     # pt at DPI 100: header title, date, date's sub-line, legend labels, notes
INTRO_SIZES = dict(brand=44, title=40, sub=26)
END_SIZES = dict(brand=44, line1=30, line2=26)

# ---- colours (BRAND_COLORS) ----
BACKGROUND_COLOR = 'white'
BRAND_COLORS = dict(ink='#15202b', muted='#5b6876', faint='#98a3ae', line='#dfe5ec', navy='#14233a', orange='#f08a24', sea='#e3eef8', panel='#f1f3f5',
                    header_date='#ffd29c', header_sub='#a9bdd6', amber='#FFB020',
                    temp='#e0601b', rain='#4a98e0', snow='#6c2795', wind='#e8710a', danger='#c0262d', night='#2f5fc4')

# ---- layout in figure fractions (0..1, origin bottom-left), as in the reference ----
HEADER_BOX = (0.0, 0.906, 1.0, 0.094)                                    # navy bar
LOGO_POSITION = (0.016 + 22 / VIDEO_WIDTH, 0.953)                         # the mark's centre
LOGO_SIZE = 44                                                           # px; rings (20, 32, 44)
LOGO_TEXT_POSITION = (0.016 + 50 / VIDEO_WIDTH, 0.953)                    # the word «osmon»
TITLE_POSITION = (0.12, 0.953)
DATE_POSITION = (0.984, 0.968)                                           # right-aligned
SUBDATE_POSITION = (0.984, 0.928)
SAFE_AREA = dict(left=0.016, right=0.016, top=0.0, bottom=0.01)           # nothing but the background goes nearer to the edge
MAP_BOX = (0.0, 0.205, 1.0, 0.701)                                        # the work area between header and legend (maps; the 15-day cards use it too)
LEGEND_POSITION = (0.016, 0.183)                                          # the legend row's baseline (x, y)
TIMELINE_POSITION = (0.016, 0.152)                                        # the chart/timeline caption
SOURCE_POSITION = (0.995, 0.01)                                           # «Bot - @ObHavo_ECMWF_bot · Kanal - @osmon_obhavo», right-bottom
SOURCE_TEXT = 'Bot - @ObHavo_ECMWF_bot · Kanal - @osmon_obhavo'
INTRO_CARD = dict(alpha=0.9, mark=(0.5, 0.78, 110), brand=(0.5, 0.64), title=(0.5, 0.56), sub=(0.5, 0.49))
END_CARD = dict(alpha=0.93, mark=(0.38, 0.84, 100), brand=(0.38, 0.70), line1=(0.38, 0.60), line2=(0.38, 0.53))
TRANSITION_DURATION = 0.2                                                # s of a cross-fade between two steps
TZ = 'Asia/Tashkent'
CONFIDENCE_DAYS = ((1, 5, 'high'), (6, 10, 'mid'), (11, 15, 'prelim'))
