"""Osmon «Туман и видимость» v4 (the owner's briefs of 23.12.2026, 10:13 and 11:07): two parts.

PART 1 — the FACTS at the period's start: airports (METAR), Uzhydromet stations (SYNOP), the Meteosat-9 «Fog» RGB (fog OR low cloud — never
called confirmed fog). The Fergana valley gets its own view whenever something is observed there.
PART 2 — the FORECAST, 24 h in eight 3-hour intervals, from ECMWF IFS 0.1° (fog risk estimated from T, Td, wind; corrected for the first
hours where a station or an airport REPORTS fog — mist is not fog). Each region with fog: first the whole region (framed with margins around
the panel and the bars), then the districts with fog; the three valley regions are shown together. Time only goes forward; a region is
zoomed into once.
Map ≈ 82 % of the frame; district names inside their districts (sized to them, never cut, never over another); no roads.

  python fog_v4.py out --data DIR [--facts DIR] [--langs ru,uz] [--workers 4]
"""
import argparse, datetime as dt, json, math, os, pathlib, re, subprocess, sys, time
import numpy as np
import cairocffi as cairo

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fog_v3 as V3
from fog_v3 import Geo, LON, LAT, ROOT, NAVY, F, RISK, SHORT, ease, lerp_cam, level, log

W, H, FPS = 3840, 2160, 30
TOP, BOT, PANEL = 150, 380, 700
MAPW = W - PANEL
V3.MAPW, V3.BOT, V3.PANEL = MAPW, BOT, PANEL     # the v3 painter's drawing uses the same frame
VALLEY = {'Наманганская обл.', 'Андижанская обл.', 'Ферганская обл.'}
X4 = {
    'ru': dict(fact='Фактическая обстановка', fc='Прогноз на 24 часа', sat='Спутник Meteosat-9, RGB «Туман» — туман или низкая облачность', obs='Наблюдения',
               fogw='туман', mist='дымка', haze='мгла', ap='аэропорт', st='станция', none_fc='Модель туман не прогнозирует', valley='Ферганская долина',
               nofact='Туман и дымка не наблюдаются', share_uz='% территории Узбекистана', share_reg='% территории области', share_val='% территории долины', near='Факт рядом'),
    'uz': dict(fact='Haqiqiy holat', fc='24 soatlik prognoz', sat='Meteosat-9 sun’iy yo‘ldoshi, «Tuman» RGB — tuman yoki past bulutlar', obs='Kuzatuvlar',
               fogw='tuman', mist='yengil tuman', haze='g‘ubor', ap='aeroport', st='stansiya', none_fc='Model tuman bashorat qilmayapti', valley='Farg‘ona vodiysi',
               nofact='Tuman kuzatilmayapti', share_uz='O‘zbekiston hududining %', share_reg='viloyat hududining %', share_val='vodiy hududining %', near='Yaqin kuzatuv'),
}


def fit_bb(bb, pad=0.10, minw=60, minh=45):
    """the camera that shows bb (km) whole in the map area, with margins on every side (title, panel and bars accounted for)"""
    x0, y0, x1, y1 = bb; w, h = max(x1 - x0, minw), max(y1 - y0, minh); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    mw, mh = MAPW - 2 * 90, H - TOP - BOT - 2 * 80
    return (cx, cy, min(mw / (w * (1 + 2 * pad)), mh / (h * (1 + 2 * pad))))


def region_bb(G, rids):
    P = np.vstack([np.vstack(G.regions[r]['rings']) for r in rids if G.regions[r]['rings']] or [np.vstack([G.districts[d]['c'] for d in range(len(G.districts)) if G.districts[d]['region'] in rids])])
    return (P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max())


def detail_bb(G, x):
    P = np.array(x['xy'] + [G.districts[d]['c'].tolist() for d in x['districts'][:10]])
    return (P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max())


def rid_of(G, name): return next(r['id'] for r in G.regions if r['name']['ru'] == name)


# ---------------------------------------------------------------- the script
def script(G, I, facts):
    ov = fit_bb(G.bb, pad=0.03); seq = []; cam = ov; cur = None; visited = set()
    add = lambda dur, **d: seq.append(dict(dur=dur, **d))
    vr = [rid_of(G, n) for n in VALLEY]; vcam = fit_bb(region_bb(G, vr))
    from matplotlib.path import Path as MP
    def where(o):
        x, y = G.P.transform(o['lon'], o['lat'])
        return next((rid for rid, ps in G.paths.items() if any(p.contains_point((x, y)) for p in ps)), None)
    seen = [o for o in facts if o['kind'] in ('fog', 'mist') or (o.get('vis') is not None and o['vis'] < 5000)]
    # PART 1 — the facts
    add(3.5, kind='hold', cam=ov, k=0, f0=0, f1=0, reg=None, part=1)
    if any(where(o) in vr for o in seen):
        add(2.4, kind='fly', a=ov, b=vcam, k=0, f0=0, f1=0, reg=None, part=1); add(6.0, kind='hold', cam=vcam, k=0, f0=0, f1=0, reg=None, part=1, view='valley'); cam = vcam
    others = {}
    for o in seen:
        r = where(o)
        if r is not None and r not in vr and o['kind'] == 'fog': others.setdefault(r, []).append(o)
    for r in list(others)[:2]:
        c = fit_bb(region_bb(G, [r])); add(2.2, kind='fly', a=cam, b=c, k=0, f0=0, f1=0, reg=None, part=1); add(4.5, kind='hold', cam=c, k=0, f0=0, f1=0, reg=None, part=1, view=r); cam = c
    if cam != ov: add(2.0, kind='fly', a=cam, b=ov, k=0, f0=0, f1=0, reg=None, part=1); cam = ov
    # PART 2 — the forecast, interval by interval
    add(2.0, kind='hold', cam=ov, k=0, f0=0, f1=0, reg=None, part=2, banner=True)
    fogr = {where(o) for o in facts if o['kind'] == 'fog'}
    for it in I:
        k = it['k']; R = sorted(it['regions'], key=lambda x: (x['r'] not in fogr, -x['cells'])); here = next((x for x in R if x['r'] == cur or (cur == 'valley' and x['r'] in vr)), None)
        new = [x for x in R if x['r'] not in visited][:(3 if k == 0 else 2) if here is None else 1]
        if k > 0:
            if here is not None: add(1.5, kind='hold', cam=cam, k=k, f0=k - 1, f1=k, reg=here, part=2); add(3.5, kind='hold', cam=cam, k=k, f0=k, f1=k, reg=here, part=2)
            else:
                if cur is not None: add(2.0, kind='fly', a=cam, b=ov, k=k, f0=k - 1, f1=k, reg=None, part=2); cam = ov; cur = None
                else: add(1.2, kind='hold', cam=ov, k=k, f0=k - 1, f1=k, reg=None, part=2)
                add(2.6 if new else (3.2 if R else 2.2), kind='hold', cam=ov, k=k, f0=k, f1=k, reg=None, part=2, note=None if R else 'none')
        for x in new:
            inv = x['r'] in vr
            rc = vcam if inv else fit_bb(region_bb(G, [x['r']])); dc = fit_bb(detail_bb(G, x), pad=0.18, minw=70, minh=50)
            if dc[2] < rc[2] * 1.25: dc = rc   # the region is already close enough: no second zoom
            add(2.2 if cur is None else 2.0, kind='fly', a=cam, b=rc, k=k, f0=k, f1=k, reg=None, part=2)
            add(2.6, kind='hold', cam=rc, k=k, f0=k, f1=k, reg=x, part=2)
            if dc is not rc: add(1.8, kind='fly', a=rc, b=dc, k=k, f0=k, f1=k, reg=x, part=2); add(4.5, kind='hold', cam=dc, k=k, f0=k, f1=k, reg=x, part=2)
            cam = dc; cur = 'valley' if inv else x['r']
            visited |= set(vr) if inv else {x['r']}
    if cur is not None: add(2.2, kind='fly', a=cam, b=ov, k=7, f0=7, f1=7, reg=None, part=2)
    add(3.0, kind='hold', cam=ov, k=7, f0=7, f1=7, reg=None, part=2, end=True)
    return seq, ov


def frames_of(seq):
    out = []; per = {}
    for s in seq:
        if s['part'] == 2: per[s['k']] = per.get(s['k'], 0) + int(round(s['dur'] * FPS))
    done = {}
    for s in seq:
        n = int(round(s['dur'] * FPS))
        for i in range(n):
            f = i / max(1, n - 1); e = ease(f)
            cam = s['cam'] if s['kind'] == 'hold' else lerp_cam(s['a'], s['b'], e)
            fld = s['f0'] + (s['f1'] - s['f0']) * ease(min(1, i / max(1, min(n, FPS) - 1)))
            ra = min(1, i / 12, (n - 1 - i) / 12) if (s['reg'] is not None and s['kind'] == 'hold' and s['dur'] >= 4) else 1.0
            if s['part'] == 2: dk = done.get(s['k'], 0); done[s['k']] = dk + 1; ptr = s['k'] + dk / max(1, per[s['k']])
            else: ptr = 0.0
            out.append(dict(cam=cam, fld=fld, k=s['k'], reg=s['reg'], ra=max(0.0, ra), note=s.get('note'), ptr=ptr, part=s['part'], view=s.get('view'),
                            banner=s.get('banner') and i < n, bf=f))
    return out


# ---------------------------------------------------------------- the painter (v3's, with the facts, the satellite and the district labels)
class Painter(V3.Painter):
    def __init__(self, G, Fi, I, life, L, start, run_label, facts, sat, sat_time, obs_time):
        super().__init__(G, Fi, I, life, L, start, run_label, None)
        self.X4 = X4[L]; self.facts = facts; self.sat_time = sat_time; self.obs_time = obs_time
        seen = [o for o in facts if o['kind'] in ('fog', 'mist') or (o.get('vis') is not None and o['vis'] < 5000)]
        ap = [o for o in seen if o['src'] == 'METAR']
        near = lambda a, b: math.hypot(a['lat'] - b['lat'], (a['lon'] - b['lon']) * 0.76) * 111 < 15
        self.marks = ap + [o for o in seen if o['src'] != 'METAR' and not any(near(o, q) for q in ap)]   # one marker per place
        from shapely.geometry import Polygon
        from shapely.ops import polylabel
        self.dlab = []   # per district: the label point (inside it) and its width (km) at that point
        for d in G.districts:
            if not d['rings']: self.dlab.append(None); continue
            poly = max((Polygon(r) for r in d['rings']), key=lambda p: p.area).buffer(0)
            try: p = polylabel(poly, tolerance=0.5)
            except Exception: p = poly.representative_point()
            x0, y0, x1, y1 = poly.bounds
            from shapely.geometry import LineString
            row = poly.intersection(LineString([(x0 - 1, p.y), (x1 + 1, p.y)])); seg = max(getattr(row, 'geoms', [row]), key=lambda g: g.length) if not row.is_empty else None
            self.dlab.append((p.x, p.y, seg.length if seg is not None else (x1 - x0), y1 - y0))
        self.sat = None
        if sat is not None:   # the satellite image (lat/lon frame) resampled onto the map's 1.5 km raster
            from scipy.ndimage import map_coordinates
            RX, RY = np.meshgrid(self.rx, self.ry); lo, la = G.P.transform(RX, RY, direction='INVERSE')
            la0, lo0, la1, lo1 = 36.0, 55.0, 46.5, 75.0; hh, ww = sat.shape[:2]   # facts.BBOX
            fi, fj = (la1 - la) / (la1 - la0) * (hh - 1), (lo - lo0) / (lo1 - lo0) * (ww - 1)
            out = np.zeros(lo.shape + (4,), np.uint8)
            for ch, cj in ((0, 2), (1, 1), (2, 0), (3, 3)): out[..., ch] = map_coordinates(sat[..., cj].astype(float), [fi, fj], order=1, mode='constant')
            a = out[..., 3].astype(float) / 255 * 0.85
            for ch in range(3): out[..., ch] = (out[..., ch] * a).astype(np.uint8)
            out[..., 3] = (a * 255).astype(np.uint8); self.sat = np.ascontiguousarray(out)

    def vs(self, v):
        if v is None: return '—'
        return (f"{v} м" if self.L == 'ru' else f"{v} m") if v < 1000 else (f"{v / 1000:.1f} км" if self.L == 'ru' else f"{v / 1000:.1f} km").replace('.', ',')

    def wxname(self, o): return {'fog': self.X4['fogw'], 'mist': self.X4['mist'], 'haze': self.X4['haze']}.get(o['kind'], '')

    def frame(self, fr):
        self._fr = fr
        return super().frame(fr)

    def fog_bands(self, fld):   # part 1 shows the satellite instead of the model
        if getattr(self, '_fr', {}).get('part') == 1: return []
        return super().fog_bands(fld)

    def stations(self, c, sx, sy, fr, zr=1.0):
        if fr['part'] == 1 and self.sat is not None:   # the satellite under the markers
            c.save()
            for r in self.G.uz:
                c.move_to(sx(r[0, 0]), sy(r[0, 1]))
                for xx, yy in r[1:]: c.line_to(sx(xx), sy(yy))
                c.close_path()
            c.clip(); fs = cairo.ImageSurface.create_for_data(bytearray(self.sat.tobytes()), cairo.FORMAT_ARGB32, self.sat.shape[1], self.sat.shape[0], self.sat.shape[1] * 4)
            c.translate(sx(self.rx[0] - 0.75), sy(self.ry[0] + 0.75)); c.scale(1.5 * self._fr['cam'][2], 1.5 * self._fr['cam'][2]); c.set_source_surface(fs, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint_with_alpha(0.45); c.restore()
        show = fr['part'] == 1 or fr['k'] == 0
        if not show: return
        for o in self.marks:
            x, y = self.G.P.transform(o['lon'], o['lat']); X, Y = sx(x), sy(y)
            if not (30 < X < MAPW - 30 and TOP + 30 < Y < H - BOT - 30): continue
            col = (0.05, 0.16, 0.42) if o['kind'] == 'fog' else (0.45, 0.52, 0.62) if o['kind'] == 'mist' else (0.62, 0.55, 0.40)
            c.new_path()
            if o['src'] == 'METAR': c.rectangle(X - 13, Y - 13, 26, 26)
            else: c.arc(X, Y, 14, 0, 2 * math.pi)
            c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(1, 1, 1); c.set_line_width(4); c.stroke()
            lab = self.vs(o['vis']) + (f" · {self.wxname(o)}" if o['kind'] and zr > 1.6 else '')
            fs = 30 if zr <= 1.6 else 34
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(fs); w = c.text_extents(lab)[4]
            lx = X + 22 if X + 22 + w + 22 < MAPW - 10 else X - 22 - w - 22
            c.rectangle(lx, Y - fs * 0.8, w + 22, fs * 1.3); c.set_source_rgb(*col); c.fill(); self.text(c, lab, lx + 11, Y + fs * 0.3, fs, True)

    def labels(self, c, sx, sy, km, fr, zr):
        taken = []; it = self.I[fr['k']]
        if zr <= 1.6:   # the overview: the 14 regions
            foggy = {x['r'] for x in it['regions']} if fr['part'] == 2 else set()
            for rid in sorted(range(len(self.rname)), key=lambda r: r not in foggy):
                x, y = self.rlab[rid]; nm = SHORT.sub('', self.rname[rid]); X, Y = sx(x), sy(y)
                size = 40 if rid in foggy else 34; bold = rid in foggy
                c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); w = c.text_extents(nm)[4]
                bx = (X - w / 2 - 8, Y - size * 0.8, X + w / 2 + 8, Y + size * 0.3)
                if bx[0] < 20 or bx[2] > MAPW - 20 or any(not (bx[2] < b[0] or bx[0] > b[2] or bx[3] < b[1] or bx[1] > b[3]) for b in taken): continue
                taken.append(bx); self.text(c, nm, X, Y + size * 0.32, size, bold, rgb=(0.08, 0.14, 0.26) if bold else (0.35, 0.40, 0.48), align=0.5, halo=(1, 1, 1))
            return
        # districts: inside the district, sized to it; the ones with fog bold; never over another, never cut by the frame
        s = fr['cam'][2]; a = min(1.0, (zr - 1.6) / 0.8)
        hot = set(fr['reg']['districts']) if fr['reg'] else set(d for x in it['regions'] for d in x['districts']) if fr['part'] == 2 else set()
        for d in sorted(range(len(self.dname)), key=lambda d: d not in hot):
            if self.dlab[d] is None: continue
            x, y, wkm, hkm = self.dlab[d]; X, Y = sx(x), sy(y)
            if not (60 < X < MAPW - 60 and TOP + 50 < Y < H - BOT - 50): continue
            nm = self.dname[d]; bold = d in hot
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
            size = 40 if bold else 34; c.set_font_size(size); w = c.text_extents(nm)[4]
            room = wkm * s * 0.88
            if w > room: size = size * room / w; c.set_font_size(size); w = room
            if size < 22 or size * 1.1 > hkm * s * 0.8: continue
            bx = (X - w / 2 - 6, Y - size * 0.8, X + w / 2 + 6, Y + size * 0.3)
            if bx[0] < 10 or bx[2] > MAPW - 10 or any(not (bx[2] < b[0] or bx[0] > b[2] or bx[3] < b[1] or bx[1] > b[3]) for b in taken): continue
            taken.append(bx)
            self.text(c, nm, X, Y + size * 0.32, size, bold, rgb=(0.05, 0.12, 0.32) if bold else (0.38, 0.43, 0.51), align=0.5, halo=(1, 1, 1), a=a)

    def top(self, c, fr):
        super().top(c, fr)
        lab = (self.X4['fact'] + ' · ' + self.ttime(self.obs_time)) if fr['part'] == 1 else self.X4['fc']
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(36); w = c.text_extents(lab)[4]
        x0 = 1240 + c.text_extents(self.run)[4] + 44 + 24; c.set_font_size(36)
        c.rectangle(x0, 44, w + 44, 62); c.set_source_rgb(*((0.80, 0.45, 0.10) if fr['part'] == 1 else (0.12, 0.42, 0.40))); c.fill(); self.text(c, lab, x0 + 22, 88, 36, True)
        if fr['part'] == 1:   # the clock shows the observation time, not an interval
            c.rectangle(W - 900, 0, 900, TOP); c.set_source_rgb(*NAVY); c.fill()
            self.text(c, self.ttime(self.obs_time, True), W - 50, 100, 62, True, rgb=(1.0, 0.82, 0.61), align=1)

    def ttime(self, iso, date=False):
        if not iso: return '—'
        t = dt.datetime.fromisoformat(iso.replace('Z', '')) + dt.timedelta(hours=5)
        return f"{t:%H:%M} · {self.day(t)}" if date else f"{t:%H:%M}"

    def panel(self, c, fr):
        if fr['part'] == 2 and not fr.get('banner'): return self.panel_fc(c, fr)
        X4 = self.X4; x0 = MAPW; c.rectangle(x0, TOP, PANEL, H - TOP - BOT); c.set_source_rgb(1, 1, 1); c.fill()
        c.move_to(x0, TOP); c.line_to(x0, H - BOT); c.set_source_rgba(*NAVY, 0.15); c.set_line_width(3); c.stroke()
        x = x0 + 44; y = TOP + 80; w = PANEL - 88
        if fr['part'] == 2:   # the banner between the parts
            for ln in self.wrap(c, X4['fc'], 52, w, True): self.text(c, ln, x, y, 52, True, rgb=(0.08, 0.14, 0.23)); y += 64
            self.text(c, self.span(0).split(' · ')[0] + ' … ' + f"{self.t(24):%H:%M}", x, y + 10, 38, rgb=(0.40, 0.46, 0.55)); return
        self.text(c, X4['obs'].upper() + ' · ' + self.ttime(self.obs_time), x, y, 30, True, rgb=(0.40, 0.46, 0.55)); y += 60
        seen = [o for o in self.facts if o['kind'] in ('fog', 'mist') or (o.get('vis') is not None and o['vis'] < 5000)]
        if fr.get('view') == 'valley':
            vr = {rid_of(self.G, n) for n in VALLEY}
            seen = [o for o in seen if self.region_of(o) in vr]
            self.text(c, X4['valley'], x, y, 44, True, rgb=(0.08, 0.14, 0.23)); y += 66
        elif isinstance(fr.get('view'), int):
            seen = [o for o in seen if self.region_of(o) == fr['view']]
            self.text(c, self.rname[fr['view']], x, y, 44, True, rgb=(0.08, 0.14, 0.23), maxw=w); y += 66
        if not seen: self.text(c, X4['nofact'], x, y, 36, rgb=(0.12, 0.17, 0.26)); y += 56
        for o in sorted(seen, key=lambda o: (o['kind'] != 'fog', o['vis'] or 1e9))[:7]:
            col = (0.05, 0.16, 0.42) if o['kind'] == 'fog' else (0.45, 0.52, 0.62) if o['kind'] == 'mist' else (0.62, 0.55, 0.40)
            c.new_path()
            if o['src'] == 'METAR': c.rectangle(x, y - 26, 24, 24)
            else: c.arc(x + 12, y - 14, 12, 0, 2 * math.pi)
            c.set_source_rgb(*col); c.fill()
            nm = re.sub(r' \((аэропорт|aeroport)\)', '', o[self.L]) + (f" ({X4['ap']})" if o['src'] == 'METAR' else '')
            self.text(c, nm, x + 40, y, 34, True, rgb=(0.10, 0.15, 0.24), maxw=w - 40); y += 44
            self.text(c, self.vs(o['vis']) + (f" · {self.wxname(o)}" if o['kind'] else '') + f" · {self.ttime(o['time'])}", x + 40, y, 32, rgb=(0.30, 0.36, 0.45)); y += 60
        if fr.get('view') == 'valley' and not any(x['r'] in {rid_of(self.G, n) for n in VALLEY} for it in self.I[:2] for x in it['regions']):
            y += 10
            for ln in self.wrap(c, X4['none_fc'] + ' (ECMWF IFS 0,1°)', 32, w, True): self.text(c, ln, x, y, 32, True, rgb=(0.80, 0.35, 0.10)); y += 44
        if self.sat is not None:
            y = H - BOT - 120
            for ln in self.wrap(c, X4['sat'] + ' · ' + self.ttime(self.sat_time), 26, w): self.text(c, ln, x, y, 26, rgb=(0.40, 0.46, 0.55)); y += 34

    def region_of(self, o):
        x, y = self.G.P.transform(o['lon'], o['lat'])
        return next((rid for rid, ps in self.G.paths.items() if any(p.contains_point((x, y)) for p in ps)), None)

    def panel_fc(self, c, fr):   # the forecast panel: compact
        X, X4 = self.X, self.X4; x0 = MAPW; c.rectangle(x0, TOP, PANEL, H - TOP - BOT); c.set_source_rgb(1, 1, 1); c.fill()
        c.move_to(x0, TOP); c.line_to(x0, H - BOT); c.set_source_rgba(*NAVY, 0.15); c.set_line_width(3); c.stroke()
        x = x0 + 44; y = TOP + 80; w = PANEL - 88; k = fr['k']; it = self.I[k]; z = fr['reg']
        self.text(c, self.span(k), x, y, 38, True, rgb=(0.86, 0.33, 0.13), maxw=w); y += 70
        if not it['regions']:
            for ln in self.wrap(c, X['none'], 40, w, True): self.text(c, ln, x, y, 40, True, rgb=(0.10, 0.15, 0.24)); y += 54
            return
        if z is None:
            self.text(c, X['zone'].upper(), x, y, 28, True, rgb=(0.40, 0.46, 0.55)); y += 56
            for e in it['regions']:
                c.rectangle(x, y - 32, 34, 34); c.set_source_rgb(*RISK[e['lv']][1]); c.fill()
                self.text(c, self.rname[e['r']], x + 50, y, 38, True, rgb=(0.08, 0.14, 0.23), maxw=w - 50); y += 60
            return
        c.push_group()
        for ln in self.wrap(c, self.rname[z['r']], 46, w, True)[:2]: self.text(c, ln, x, y, 46, True, rgb=(0.08, 0.14, 0.23)); y += 56
        y += 8; c.rectangle(x, y - 32, 40, 36); c.set_source_rgb(*RISK[z['lv']][1]); c.fill()
        self.text(c, f"{X['risk']}: {X['lv'][z['lv']]}", x + 56, y, 36, True, rgb=(0.08, 0.14, 0.23), maxw=w - 56); y += 44
        self.text(c, X['poss'], x + 56, y, 28, rgb=(0.40, 0.46, 0.55)); y += 64
        self.text(c, X['dist'], x, y, 28, True, rgb=(0.40, 0.46, 0.55)); y += 48
        ds = [self.dname[d] for d in z['districts']]; txt = ', '.join(ds[:8]) + (' ' + X['more'].format(n=len(ds) - 8) if len(ds) > 8 else '')
        for ln in self.wrap(c, txt, 34, w)[:6]: self.text(c, ln, x, y, 34, rgb=(0.12, 0.17, 0.26)); y += 46
        y += 30; lf = self.life[z['r']]
        rows = [(X['form'], self.span(lf['first']) if lf['first'] > 0 else f"≤ {self.t(0):%H:%M}"), (X['peak'], self.span(lf['peak'])),
                (X['diss'], X['until'].format(t=f"{self.t(24):%H:%M} {self.day(self.t(24))}") if lf['last'] == 7 else f"{self.t(3 * lf['last'] + 3):%H:%M}")]
        for kn, v in rows: self.text(c, kn, x, y, 26, rgb=(0.40, 0.46, 0.55)); y += 40; self.text(c, v, x, y, 34, True, rgb=(0.08, 0.14, 0.23), maxw=w); y += 56
        near = [o for o in self.facts if self.region_of(o) == z['r'] and o.get('vis') is not None and (o['vis'] < 5000 or o['kind'])]
        if near:   # the facts nearby — kept apart from the forecast
            y += 16; self.text(c, X4['near'].upper() + ' · ' + self.ttime(self.obs_time), x, y, 26, True, rgb=(0.80, 0.45, 0.10)); y += 44
            for o in sorted(near, key=lambda o: o['vis'])[:2]:
                nm = re.sub(r' \((аэропорт|aeroport)\)', '', o[self.L]) + (f" ({X4['ap']})" if o['src'] == 'METAR' else '')
                self.text(c, f"{nm}: {self.vs(o['vis'])}" + (f", {self.wxname(o)}" if o['kind'] else ''), x, y, 32, rgb=(0.12, 0.17, 0.26), maxw=w); y += 44
        c.pop_group_to_source(); c.paint_with_alpha(fr['ra'])

    def bottom(self, c, fr):   # the shares: Uzbekistan (bars) and the current region (line), each named with its own territory
        X, X4 = self.X, self.X4; y0 = H - BOT; c.rectangle(0, y0, W, BOT); c.set_source_rgb(0.97, 0.975, 0.98); c.fill()
        c.move_to(0, y0); c.line_to(W, y0); c.set_source_rgba(*NAVY, 0.18); c.set_line_width(3); c.stroke()
        self.text(c, X['risk'], 60, y0 + 70, 36, True, rgb=(0.10, 0.15, 0.24))
        for i, (_, col, al) in enumerate(RISK):
            yy = y0 + 130 + i * 62; c.rectangle(60, yy - 36, 60, 40); c.set_source_rgba(*col, al + 0.15); c.fill(); self.text(c, X['lv'][i], 136, yy, 36, rgb=(0.15, 0.20, 0.30))
        x0, x1 = 560, W - 330; base, topy = y0 + 285, y0 + 100; bw = (x1 - x0) / 8
        mx = max(0.5, max(it['share'] for it in self.I) * 1.2)
        c.rectangle(x0, y0 + 32, 34, 30); c.set_source_rgba(*RISK[1][1], 0.85); c.fill(); self.text(c, X4['share_uz'], x0 + 46, y0 + 58, 30, True, rgb=(0.25, 0.31, 0.40))
        zr = fr['reg']['r'] if fr['reg'] else None
        if zr is not None:
            rc = self.rcells.get(zr, 1); rs = [100 * it['cells'].get(zr, 0) / rc for it in self.I]; mr = max(5.0, max(rs) * 1.2)
            lx = x0 + 760; c.move_to(lx, y0 + 47); c.line_to(lx + 40, y0 + 47); c.set_source_rgb(0.86, 0.33, 0.13); c.set_line_width(6); c.stroke()
            self.text(c, f"{SHORT.sub('', self.rname[zr])}: " + (X4['share_val'] if self.rname[zr] == X4['valley'] else X4['share_reg']), lx + 52, y0 + 58, 30, True, rgb=(0.86, 0.33, 0.13))
        for it in self.I:
            k = it['k']; bx = x0 + k * bw
            if fr['part'] == 2 and k == fr['k']: c.rectangle(bx + 4, topy - 14, bw - 8, base - topy + 14); c.set_source_rgba(1.0, 0.82, 0.61, 0.35); c.fill()
            h = (base - topy) * it['share'] / mx; c.rectangle(bx + 24, base - h, bw - 48, h); c.set_source_rgba(*RISK[1][1], 0.85); c.fill()
            self.text(c, f"{it['share']:.1f}".replace('.', ','), bx + bw / 2, base - h - 12, 28, True, rgb=(0.15, 0.20, 0.30), align=0.5)
            self.text(c, f"{self.t(3 * k):%H:%M}", bx, base + 46, 30, rgb=(0.25, 0.31, 0.40), align=0.5)
        self.text(c, f"{self.t(24):%H:%M}", x1, base + 46, 30, rgb=(0.25, 0.31, 0.40), align=0.5)
        if zr is not None:   # the region's own share, as a step line on its own scale
            c.new_path()
            for k, v in enumerate(rs):
                yy = base - (base - topy) * v / mr; c.line_to(x0 + k * bw + 10, yy); c.line_to(x0 + (k + 1) * bw - 10, yy)
            c.set_source_rgb(0.86, 0.33, 0.13); c.set_line_width(6); c.stroke()
        c.move_to(x0, base); c.line_to(x1, base); c.set_source_rgba(*NAVY, 0.5); c.set_line_width(3); c.stroke()
        if fr['part'] == 2:
            px = x0 + bw * fr['ptr']; c.move_to(px, topy - 24); c.line_to(px, base + 8); c.set_source_rgb(0.86, 0.33, 0.13); c.set_line_width(6); c.stroke()
            c.new_path(); c.arc(px, topy - 24, 12, 0, 2 * math.pi); c.fill()
        self.text(c, self.src4, x0, H - 14, 22, rgb=(0.40, 0.45, 0.53))
        c.save(); c.translate(W - 280, y0 + 50); c.scale(230 / self.seal.get_width(), 230 / self.seal.get_height()); c.set_source_surface(self.seal, 0, 0); c.paint_with_alpha(0.9); c.restore()


SRC = {'ru': 'Факт: METAR аэропортов (aviationweather.gov), станции Узгидромета (SYNOP), Meteosat-9 (EUMETSAT) · Прогноз: ECMWF IFS 0,1°, риск тумана — расчётная оценка · Материал подготовлен Osmon и не является официальным прогнозом Узгидромета',
       'uz': 'Haqiqat: aeroportlar METAR (aviationweather.gov), O‘zgidromet stansiyalari (SYNOP), Meteosat-9 (EUMETSAT) · Prognoz: ECMWF IFS 0,1°, tuman xavfi — hisoblangan baho · Material Osmon tomonidan tayyorlangan, O‘zgidrometning rasmiy prognozi emas'}


def render(args):
    L, i0, i1, path, data = args
    G = Geo(); V = np.load(data['V']); Z = np.load(data['Z']) if data.get('Z') else None
    facts = data['facts']; corr = [o for o in facts if o['kind'] == 'fog' and o.get('vis') is not None and o['vis'] < 1000]   # only reported FOG corrects the model
    Fi, I, life = V3.analyse(G, V, corr, Z)
    sat = np.load(data['sat']) if data.get('sat') else None
    P = Painter(G, Fi, I, life, L, dt.datetime.fromisoformat(data['start']), data['run'][L], facts, sat, data.get('sat_time'), data.get('obs_time'))
    P.cells_uz = data['cells_uz']; P.rcells = {int(k): v for k, v in data['rcells'].items()}; P.src4 = SRC[L]
    seq, ov = script(G, I, facts); P.ov_s = ov[2]; fr = frames_of(seq)[i0:i1]
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=1920:1080:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '21', '-profile:v', 'high', '-g', '60', '-an',
                            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', path], stdin=subprocess.PIPE)
    t0 = time.time()
    for j, f in enumerate(fr):
        S = P.frame(f); S.flush(); enc.stdin.write(bytes(S.get_data()))
        if j % 300 == 0: log(L, i0 + j, f'{(time.time() - t0) / (j + 1):.2f} s/frame')
    enc.stdin.close(); enc.wait(); return path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', required=True); ap.add_argument('--facts')
    ap.add_argument('--langs', default='ru,uz'); ap.add_argument('--workers', type=int, default=2); ap.add_argument('--stills')
    a = ap.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); G = Geo()
    D = pathlib.Path(a.data); meta = json.load(open(D / 'fog_meta.json')); npz = np.load(D / 'fog_fields.npz'); V = npz['V']; Z = npz['Z'] if 'Z' in npz and npz['Z'].ndim == 2 else None
    start = dt.datetime.fromisoformat(meta['start']); rl = dt.datetime.fromisoformat(meta['run_local'])
    run = {L: V3.TX[L]['run'].format(r=(f"{rl.day}-{V3.TX[L]['mon'][rl.month - 1]} {rl:%H:%M}" if L == 'uz' else f"{rl.day} {V3.TX[L]['mon'][rl.month - 1]} {rl:%H:%M}")) for L in V3.TX}
    FD = pathlib.Path(a.facts or a.data); fj = json.load(open(FD / 'facts.json')) if (FD / 'facts.json').exists() else dict(metar=[], synop=[])
    facts = fj.get('metar', []) + fj.get('synop', []); obs_time = max((o['time'] for o in facts), default=None)
    log('facts:', [(o['src'], o['ru'], o['vis'], o['kind'], o['time']) for o in facts if o['kind'] or (o['vis'] or 1e9) < 5000])
    np.save(out / 'V.npy', V)
    if Z is not None: np.save(out / 'Z.npy', Z)
    corr = [o for o in facts if o['kind'] == 'fog' and o.get('vis') is not None and o['vis'] < 1000]
    Fi, I, life = V3.analyse(G, V, corr, Z)
    LO, LA = np.meshgrid(LON, LAT); X, Y = G.P.transform(LO, LA); pts = np.column_stack([X.ravel(), Y.ravel()])
    cells_uz = int(sum(p.contains_points(pts).sum() for p in G.uzpaths))
    rcells = {rid: int(sum(p.contains_points(pts).sum() for p in ps)) for rid, ps in G.paths.items()}
    for it in I: log('interval', it['k'], f"{it['share']:.2f}%", [(G.regions[x['r']]['name']['ru'], x['cells'], x['lv']) for x in it['regions']])
    seq, ov = script(G, I, facts); frames = frames_of(seq); n = len(frames); log(n, 'frames', round(n / FPS, 1), 's')
    sat = str(FD / 'sat.npy') if (FD / 'sat.npy').exists() else None
    data = dict(V=str(out / 'V.npy'), Z=str(out / 'Z.npy') if Z is not None else None, start=start.isoformat(), run=run, cells_uz=cells_uz, rcells=rcells,
                facts=facts, sat=sat, sat_time=fj.get('sat_time'), obs_time=obs_time)
    if a.stills:
        for L in a.langs.split(','):
            P = Painter(G, Fi, I, life, L, start, run[L], facts, np.load(sat) if sat else None, fj.get('sat_time'), obs_time)
            P.cells_uz = cells_uz; P.rcells = rcells; P.src4 = SRC[L]; P.ov_s = ov[2]
            for k in map(int, a.stills.split(',')):
                if k < n: P.frame(frames[k]).write_to_png(str(out / f'still_{L}_{k:04d}.png'))
        json.dump([dict(i=i, part=f['part'], k=f['k'], view=f['view'], reg=f['reg']['r'] if f['reg'] else None) for i, f in enumerate(frames) if i % 30 == 0], open(out / 'timeline.json', 'w'))
        return
    from multiprocessing import Pool
    files = {}
    for L in a.langs.split(','):
        k = a.workers; cut = [n * i // k for i in range(k + 1)]; parts = [str(out / f'part_{L}_{i}.mp4') for i in range(k)]
        with Pool(k) as pool: pool.map(render, [(L, cut[i], cut[i + 1], parts[i], data) for i in range(k)])
        (out / 'list.txt').write_text(''.join(f"file '{p}'\n" for p in parts))
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(out / 'list.txt'), '-c', 'copy', '-movflags', '+faststart', str(out / f'fog_{L}.mp4')], check=True)
        for p in parts: os.remove(p)
        files[L] = f'fog_{L}.mp4'; log('done', L, (out / files[L]).stat().st_size // 1024, 'KB')
    for f in ('list.txt', 'V.npy', 'Z.npy'): (out / f).unlink(missing_ok=True)
    info = V3.texts(G, I, life, start, meta.get('run_local'), [dict(o, kind=o['kind'] if o['kind'] in ('fog', 'mist') else None) for o in facts if o['kind'] in ('fog', 'mist')])
    json.dump(dict(info, key=f"{start:%Y-%m-%d}_{'am' if start.hour < 14 else 'pm'}", start=start.isoformat(timespec='minutes'), demo=False, fog=True, files=files, version=4,
                   facts=facts, sat_time=fj.get('sat_time'), run=meta.get('run'), run_local=meta.get('run_local'), made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')),
              open(out / 'fog.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
