"""Osmon «Туман и видимость» v5 (the owner's brief of 23.12.2026, 12:23).

Three kinds of information, never mixed:
  FACTS      — airports (METAR, with their FG/BR codes), Uzhydromet stations (SYNOP): point markers only, never spread to the districts around;
               Meteosat-9 «Fog» RGB as its own layer with its own legend (fog OR low cloud).
  FORECAST   — ECMWF IFS 0.1° (main): the zones of the calculated fog risk (T, Td, wind; low cloud with saturated calm air; none above 2000 m).
  COMPARISON — NOAA GFS 0.25° visibility (a direct forecast) and ECMWF AIFS 0.25° (6-hourly, the same estimate) — numbers in the panel.
Camera: only where the forecast has fog or a station/airport reports it; a region first whole, then its foggy districts; the Fergana valley
first whole; every 3-hour interval shows the districts it concerns (the camera pans from region to region; it does not go back to the overview
while fog stays somewhere). Light relief from the model's terrain. Size target 8–15 MB.

  python fog_v5.py out --data DIR [--langs ru,uz] [--workers 4] [--stills 1,2,3]
"""
import argparse, datetime as dt, json, math, os, pathlib, re, subprocess, sys, time
import numpy as np
import cairocffi as cairo

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fog_v3 as V3, fog_v4 as V4
from fog_v3 import Geo, LON, LAT, NAVY, F, RISK, SHORT, ease, lerp_cam, log
from fog_v4 import W, H, FPS, TOP, BOT, PANEL, MAPW, VALLEY, fit_bb, region_bb, detail_bb, rid_of

NOTE = {'ru': 'Материал подготовлен Osmon на основе метеорологических моделей и доступных наблюдений. Не является официальным прогнозом Узгидромета.',
        'uz': 'Material Osmon tomonidan meteorologik modellar va mavjud kuzatuvlar asosida tayyorlangan. O‘zgidrometning rasmiy prognozi hisoblanmaydi.'}
X5 = {'ru': dict(vis_fc='Видимость по прогнозу GFS', gfs_clear='более 10 км (тумана нет)', ifs='IFS: риск', aifs='AIFS', aifs_no='AIFS: нет шага (6 ч)', gfs_no='GFS: нет данных', yes='туман', no='нет тумана',
                 upd='Обновление данных', fc_lbl='ПРОГНОЗ', sat_leg='Спутник Meteosat-9 «Туман»: светлые и жёлто-зелёные — туман или низкая облачность; розовые — ясно',
                 st='станция', ap='аэропорт', obs_only='Наблюдается, но модель туман не прогнозирует', lg_fog='Подтверждённый туман — наблюдение (FG)', lg_mist='Дымка — наблюдение (BR), не туман', lg_sat='Низкая облачность или туман — спутник', lg_risk='Риск тумана — прогноз ECMWF IFS', none_here='В этом интервале туман не ожидается'),
      'uz': dict(vis_fc='GFS prognozi bo‘yicha ko‘rinish', gfs_clear='10 km dan ortiq (tuman yo‘q)', ifs='IFS: xavf', aifs='AIFS', aifs_no='AIFS: qadam yo‘q (6 soat)', gfs_no='GFS: ma’lumot yo‘q', yes='tuman', no='tuman yo‘q',
                 upd='Ma’lumotlar yangilanishi', fc_lbl='PROGNOZ', sat_leg='Meteosat-9 «Tuman»: och va sariq-yashil — tuman yoki past bulutlar; pushti — ochiq osmon',
                 st='stansiya', ap='aeroport', obs_only='Kuzatilmoqda, lekin model tuman bashorat qilmayapti', lg_fog='Tasdiqlangan tuman — kuzatuv (FG)', lg_mist='Yengil tuman — kuzatuv (BR), tuman emas', lg_sat='Past bulutlar yoki tuman — sun’iy yo‘ldosh', lg_risk='Tuman xavfi — ECMWF IFS prognozi', none_here='Bu oraliqda tuman kutilmaydi')}
TASHKENT = (69.28, 41.31)
hexc = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
V3.RISK[:] = [(200, hexc('#72879D'), 0.90), (500, hexc('#A3B5C7'), 0.90), (1000, hexc('#D6E0E9'), 1.0)]   # high · elevated · moderate (owner's palette, 23.12)
LOWC = hexc('#FFFFFF')   # the satellite's low cloud / fog: white veil


# ---------------------------------------------------------------- the camera: one continuous episode per region (owner, 23.12 12:38)
def episodes(G, I, facts):
    """the regions to visit, in order: the Fergana valley (one zone) if it has observed fog/mist or forecast fog; then Surkhandarya; then the others
    with forecast fog or reported fog — each once. Max 4 episodes (the rest stays on the overview)."""
    vr = [rid_of(G, n) for n in VALLEY]
    def where(o):
        x, y = G.P.transform(o['lon'], o['lat'])
        return next((rid for rid, ps in G.paths.items() if any(p.contains_point((x, y)) for p in ps)), None)
    fc = {}
    for it in I:
        for x in it['all']: fc[x['r']] = fc.get(x['r'], 0) + x['cells']
    obs = {where(o) for o in facts if o['kind'] in ('fog', 'mist')}; obsfog = {where(o) for o in facts if o['kind'] == 'fog'}
    eps = []
    if any(r in fc or r in obs for r in vr): eps.append(('valley', vr))
    sur = rid_of(G, 'Сурхандарьинская обл.')
    if sur in fc or sur in obsfog: eps.append((sur, [sur]))
    rest = sorted([r for r in set(fc) | obsfog if r is not None and r not in vr and r != sur], key=lambda r: -fc.get(r, 0))
    eps += [(r, [r]) for r in rest]
    return eps[:4]


def zone(G, I, rids, k):
    """the episode's zone in interval k: its foggy cells, districts and the highest risk (merged over its regions)"""
    xs = [x for x in I[k]['all'] if x['r'] in rids]
    if not xs: return None
    ds = []
    for x in sorted(xs, key=lambda x: -x['cells']): ds += [d for d in x['districts'] if d not in ds]
    return dict(r=xs[0]['r'], rids=rids, lv=min(x['lv'] for x in xs), districts=ds, xy=sum((x['xy'] for x in xs), []), cells=sum(x['cells'] for x in xs))


def script(G, I, facts):
    ov = fit_bb(G.bb, pad=0.03); seq = []; cam = ov
    add = lambda dur, **d: seq.append(dict(dur=dur, **d))
    add(3.5, kind='hold', cam=ov, k=0, f0=0, f1=0, reg=None, part=1, ep=None)                       # Uzbekistan: the facts
    for key, rids in episodes(G, I, facts):
        whole = fit_bb(region_bb(G, rids)); allxy = sum((x['xy'] for it in I for x in it['all'] if x['r'] in rids), [])
        if allxy:   # the closer view: where the fog of the whole 24 h is, with its districts — one framing for the episode
            P = np.array(allxy); det = fit_bb((P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max()), pad=0.20, minw=80, minh=55)
            if det[2] < whole[2] * 1.3: det = whole
        else: det = whole
        ep = dict(key=key, rids=rids)
        add(2.4, kind='fly', a=cam, b=whole, k=0, f0=0, f1=0, reg=None, part=1, ep=ep)
        add(3.2, kind='hold', cam=whole, k=0, f0=0, f1=0, reg=None, part=1, ep=ep, view=key)          # the facts in the region
        if det is not whole: add(1.8, kind='fly', a=whole, b=det, k=0, f0=0, f1=0, reg=zone(G, I, rids, 0), part=2, ep=ep)
        for k in range(8):                                                                             # the 24 hours, in place
            z = zone(G, I, rids, k)
            add(1.0 if k else 0.6, kind='hold', cam=det, k=k, f0=max(0, k - 1), f1=k, reg=z, part=2, ep=ep, note=None if z else 'none')
            add(1.9, kind='hold', cam=det, k=k, f0=k, f1=k, reg=z, part=2, ep=ep, note=None if z else 'none')
        cam = det
    add(2.4, kind='fly', a=cam, b=ov, k=7, f0=7, f1=7, reg=None, part=2, ep=None)
    add(3.0, kind='hold', cam=ov, k=7, f0=7, f1=7, reg=None, part=2, ep=None, end=True)                # the final map
    return seq, ov


def frames_of(seq):
    out = []; per = {}
    for j, s in enumerate(seq):
        if s['part'] == 2 and s.get('ep') is not None: per[(id(s['ep']), s['k'])] = per.get((id(s['ep']), s['k']), 0) + int(round(s['dur'] * FPS))
    done = {}
    for s in seq:
        n = int(round(s['dur'] * FPS))
        for i in range(n):
            f = i / max(1, n - 1); e = ease(f)
            cam = s['cam'] if s['kind'] == 'hold' else lerp_cam(s['a'], s['b'], e)
            fld = s['f0'] + (s['f1'] - s['f0']) * ease(min(1, i / max(1, min(n, FPS) - 1)))
            key = (id(s['ep']), s['k']) if s.get('ep') is not None else None
            if s['part'] == 2 and key in per: dk = done.get(key, 0); done[key] = dk + 1; ptr = s['k'] + dk / max(1, per[key])
            else: ptr = 8.0 if s.get('end') or (s['part'] == 2 and s.get('ep') is None) else 0.0
            out.append(dict(cam=cam, fld=fld, k=s['k'], reg=s['reg'], ra=1.0, note=s.get('note'), ptr=ptr, part=s['part'], view=s.get('view'),
                            banner=False, bf=f, ep=s.get('ep'), end=s.get('end', False) or (s['part'] == 2 and s.get('ep') is None)))
    return out


class Painter(V4.Painter):
    def __init__(self, G, Fi, I, life, L, start, run_label, facts, sat, sat_time, obs_time, Z, gfs, aifs, mm):
        super().__init__(G, Fi, I, life, L, start, run_label, facts, sat, sat_time, obs_time)
        self.X5 = X5[L]; self.gfs, self.aifs, self.mm = gfs, aifs, mm; self._rs = {}
        self.BG, self.LAND, self.SOFT = hexc('#E9ECF0'), hexc('#F5F6F8'), True; self.EDGE = hexc('#8A9BAE')
        self.sat = None
        if sat is not None:   # the satellite INTERPRETED: only the low cloud / fog signature of the «Fog» RGB (aqua to yellow-green), not every cloud
            from scipy.ndimage import map_coordinates, gaussian_filter
            R, Gc, B, A = [sat[..., i].astype(float) for i in range(4)]
            m = (A > 0) & (Gc > R + 10) & (Gc >= B - 10) & (Gc > 110)
            m = gaussian_filter(m.astype(float), 1.0)
            RX, RY = np.meshgrid(self.rx, self.ry); lo, la = G.P.transform(RX, RY, direction='INVERSE')
            la0, lo0, la1, lo1 = 36.0, 55.0, 46.5, 75.0; hh, ww = m.shape
            mm_ = map_coordinates(m, [(la1 - la) / (la1 - la0) * (hh - 1), (lo - lo0) / (lo1 - lo0) * (ww - 1)], order=1, mode='constant')
            a = np.clip((mm_ - 0.25) / 0.5, 0, 1) * 0.70; out = np.zeros(mm_.shape + (4,), np.uint8)
            for ch in range(3): out[..., ch] = (255 * a).astype(np.uint8)
            out[..., 3] = (255 * a).astype(np.uint8); self.sat = np.ascontiguousarray(out); self.sat_share = float((m > 0.5).mean())
        for r in G.regions:   # a region without its own polygon (Tashkent city): its real place, never the frame's centre
            if not r['rings'] and r['name']['ru'].startswith('Ташкент'): self.rlab[r['id']] = tuple(G.P.transform(*TASHKENT))
        self.marks = [o for o in self.marks if True]
        self.relief = None
        if Z is not None:   # a light hillshade from the model's terrain (0.1°): mountains, plains, valleys — no detail beyond the grid
            from scipy.ndimage import zoom, map_coordinates
            z = zoom(Z, 3, order=3); dy, dx = np.gradient(z, 3.7, 2.8)   # km per cell (0.1°/3 at ~41°N)
            slope = np.arctan(np.hypot(dx, dy) / 1000 * 6); asp = np.arctan2(-dx, dy)
            az, alt = math.radians(315), math.radians(45)
            hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - asp)
            fi, fj = (self.fi * 3), (self.fj * 3)
            h = map_coordinates(hs, [fi, fj], order=1, mode='nearest'); h0 = math.sin(alt)
            shade = np.clip((h0 - h) * 1.6, 0, 1); light = np.clip((h - h0) * 1.2, 0, 1)
            out = np.zeros(h.shape + (4,), np.uint8)
            a = (shade * 0.13 * 255).astype(np.uint8); out[..., 0] = (0.30 * a).astype(np.uint8); out[..., 1] = (0.25 * a).astype(np.uint8); out[..., 2] = (0.20 * a).astype(np.uint8); out[..., 3] = a
            self.relief = np.ascontiguousarray(out)

    def under(self, c, sx, sy, s):
        if self.relief is None: return
        c.save()
        for r in self.G.uz:   # the relief only on Uzbekistan's land: outside it, shading could pass for cloud
            c.move_to(sx(r[0, 0]), sy(r[0, 1]))
            for xx, yy in r[1:]: c.line_to(sx(xx), sy(yy))
            c.close_path()
        c.clip()
        fs = cairo.ImageSurface.create_for_data(bytearray(self.relief.tobytes()), cairo.FORMAT_ARGB32, self.relief.shape[1], self.relief.shape[0], self.relief.shape[1] * 4)
        c.translate(sx(self.rx[0] - 0.75), sy(self.ry[0] + 0.75)); c.scale(1.5 * s, 1.5 * s); c.set_source_surface(fs, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint(); c.restore()

    def stations(self, c, sx, sy, fr, zr=1.0):
        super().stations(c, sx, sy, fr, zr)
        X5 = self.X5; items = [('fog', X5['lg_fog']), ('mist', X5['lg_mist'])] + ([('sat', X5['lg_sat'])] if fr['part'] == 1 and self.sat is not None else []) + ([('risk', X5['lg_risk'])] if fr['part'] == 2 else [])
        x0, y0 = 40, H - BOT - 30 - 52 * len(items); c.rectangle(x0, y0 - 14, 760, 52 * len(items) + 20); c.set_source_rgba(1, 1, 1, 0.9); c.fill()
        for i, (kd, t) in enumerate(items):
            yy = y0 + 22 + 52 * i; c.new_path()
            if kd == 'fog': c.rectangle(x0 + 20, yy - 13, 26, 26); c.set_source_rgb(0.05, 0.16, 0.42); c.fill()
            elif kd == 'mist': c.arc(x0 + 33, yy, 13, 0, 2 * math.pi); c.set_source_rgb(0.45, 0.52, 0.62); c.fill()
            elif kd == 'sat': c.rectangle(x0 + 14, yy - 16, 40, 32); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(0.62, 0.66, 0.72); c.set_line_width(2); c.set_dash([6, 4]); c.stroke(); c.set_dash([])
            else:
                for j, (_, col, al) in enumerate(reversed(V3.RISK)): c.rectangle(x0 + 10 + j * 18, yy - 14, 18, 28); c.set_source_rgb(*col); c.fill()
            self.text(c, t, x0 + 76, yy + 10, 28, rgb=(0.15, 0.20, 0.30), maxw=670)

    def ep_life(self, rids):
        ks = [it['k'] for it in self.I if any(x['r'] in rids for x in it['all'])]
        if not ks: return dict(first=0, last=0, peak=0)
        pk = max(ks, key=lambda k: sum(x['cells'] for x in self.I[k]['all'] if x['r'] in rids))
        return dict(first=ks[0], last=ks[-1], peak=pk)

    def wxname(self, o):
        n = super().wxname(o); code = (o.get('wx') or '').strip()
        return f"{n} ({code})" if n and o['src'] == 'METAR' and code else n

    def region_stats(self, x, k):
        """GFS visibility over the region's foggy cells in this interval; AIFS: fog risk there, if AIFS has a step"""
        key = (x['r'], k)
        if key in self._rs: return self._rs[key]
        cells = np.array([[int(round((self.G.P.transform(*xy, direction='INVERSE')[1] - LAT[0]) / 0.1)), int(round((self.G.P.transform(*xy, direction='INVERSE')[0] - LON[0]) / 0.1))] for xy in x['xy']])
        g = a = None
        if self.gfs is not None and len(cells):
            v = np.minimum(self.gfs[k][cells[:, 0], cells[:, 1]], self.gfs[k + 1][cells[:, 0], cells[:, 1]]); g = (float(np.nanpercentile(v, 10)), float(np.nanpercentile(v, 50)))
        if self.aifs is not None and len(cells):
            vv = [self.aifs[j][cells[:, 0], cells[:, 1]] for j in (k, k + 1) if not np.isnan(self.aifs[j]).all()]
            if vv: a = bool((np.nanmin(np.array(vv), axis=0) < 1000).mean() > 0.2)
        self._rs[key] = (g, a); return g, a

    def panel_fc(self, c, fr):
        X, X5 = self.X, self.X5; z = fr['reg']; k = fr['k']; ep = fr.get('ep')
        if z is None and ep is None: return super().panel_fc(c, fr)
        title = self.X4['valley'] if ep and ep['key'] == 'valley' else self.rname[(z or {'r': ep['rids'][0]})['r']]
        if z is None:
            x0 = MAPW; c.rectangle(x0, TOP, PANEL, H - TOP - BOT); c.set_source_rgb(1, 1, 1); c.fill()
            x = x0 + 44; y = TOP + 76; w = PANEL - 88
            self.text(c, self.span(k), x, y, 36, True, rgb=(0.86, 0.33, 0.13), maxw=w); y += 64
            for ln in self.wrap(c, title, 44, w, True)[:2]: self.text(c, ln, x, y, 44, True, rgb=(0.08, 0.14, 0.23)); y += 54
            for ln in self.wrap(c, X5['none_here'], 34, w): self.text(c, ln, x, y + 20, 34, rgb=(0.30, 0.36, 0.45)); y += 46
            return
        x0 = MAPW; c.rectangle(x0, TOP, PANEL, H - TOP - BOT); c.set_source_rgb(1, 1, 1); c.fill()
        c.move_to(x0, TOP); c.line_to(x0, H - BOT); c.set_source_rgba(*NAVY, 0.15); c.set_line_width(3); c.stroke()
        x = x0 + 44; y = TOP + 76; w = PANEL - 88
        self.text(c, self.span(k), x, y, 36, True, rgb=(0.86, 0.33, 0.13), maxw=w); y += 64
        for ln in self.wrap(c, title, 44, w, True)[:2]: self.text(c, ln, x, y, 44, True, rgb=(0.08, 0.14, 0.23)); y += 54
        y += 6; c.rectangle(x, y - 30, 38, 34); c.set_source_rgb(*RISK[z['lv']][1]); c.fill()
        self.text(c, f"{X['risk']}: {X['lv'][z['lv']]}", x + 52, y, 34, True, rgb=(0.08, 0.14, 0.23), maxw=w - 52); y += 40
        self.text(c, 'ECMWF IFS 0,1° · ' + X['poss'], x + 52, y, 26, rgb=(0.40, 0.46, 0.55), maxw=w - 52); y += 54
        g, a = self.region_stats(z, k)
        self.text(c, X5['vis_fc'], x, y, 26, True, rgb=(0.40, 0.46, 0.55)); y += 42
        gt = X5['gfs_no'] if not g else (X5['gfs_clear'] if g[0] >= 10000 else f"{self.vs(int(round(g[0], -1)))} … {self.vs(int(round(min(g[1], 10000), -1)))}" + (' +' if g[1] > 10000 else ''))
        self.text(c, gt, x, y, 34, True, rgb=(0.08, 0.14, 0.23), maxw=w); y += 44
        self.text(c, (f"{X5['aifs']}: {X5['yes'] if a else X5['no']}" if a is not None else X5['aifs_no']), x, y, 28, rgb=(0.30, 0.36, 0.45)); y += 56
        self.text(c, X['dist'], x, y, 26, True, rgb=(0.40, 0.46, 0.55)); y += 44
        ds = [self.dname[d] for d in z['districts']]; txt = ', '.join(ds[:8]) + (' ' + X['more'].format(n=len(ds) - 8) if len(ds) > 8 else '')
        for ln in self.wrap(c, txt, 32, w)[:5]: self.text(c, ln, x, y, 32, rgb=(0.12, 0.17, 0.26)); y += 42
        y += 22; lf = self.ep_life(z.get('rids', [z['r']]))
        rows = [(X['form'], self.span(lf['first']) if lf['first'] > 0 else f"≤ {self.t(0):%H:%M}"),
                (X['diss'], X['until'].format(t=f"{self.t(24):%H:%M} {self.day(self.t(24))}") if lf['last'] == 7 else f"{self.t(3 * lf['last'] + 3):%H:%M}")]
        for kn, v in rows: self.text(c, kn, x, y, 24, rgb=(0.40, 0.46, 0.55)); y += 36; self.text(c, v, x, y, 32, True, rgb=(0.08, 0.14, 0.23), maxw=w); y += 50
        near = [o for o in self.facts if self.region_of(o) in z.get('rids', [z['r']]) and (o['kind'] or (o.get('vis') or 1e9) < 5000)]
        if near:
            y += 8; self.text(c, self.X4['near'].upper() + ' · ' + self.ttime(self.obs_time), x, y, 24, True, rgb=(0.80, 0.45, 0.10)); y += 40
            for o in sorted(near, key=lambda o: o['vis'] or 1e9)[:2]:
                nm = re.sub(r' \((аэропорт|aeroport)\)', '', o[self.L]) + (f" ({X5['ap']})" if o['src'] == 'METAR' else '')
                self.text(c, f"{nm}: {self.vs(o['vis'])}" + (f", {self.wxname(o)}" if o['kind'] else ''), x, y, 28, rgb=(0.12, 0.17, 0.26), maxw=w); y += 38
        # the data times, at the bottom of the panel
        y = H - BOT - 30 - 34 * 3
        self.text(c, X5['upd'].upper(), x, y, 22, True, rgb=(0.45, 0.50, 0.58)); y += 32
        for t in self.mm: self.text(c, t, x, y, 22, rgb=(0.45, 0.50, 0.58), maxw=w); y += 30

    def bottom(self, c, fr):
        ep = fr.get('ep'); keep = fr['reg']
        if ep is not None and fr['reg'] is None: fr = dict(fr, reg=dict(r=ep['rids'][0], rids=ep['rids']))
        if fr['reg'] is not None:   # the share of the episode's own territory (the valley = its three regions)
            rids = fr['reg'].get('rids', [fr['reg']['r']]); tot = sum(self.rcells.get(r, 0) for r in rids) or 1
            self._rc_backup = self.rcells; self.rcells = {**self.rcells, rids[0]: tot}
            for it in self.I: it['_c'] = it['cells']; it['cells'] = {**it['cells'], rids[0]: sum(it['cells'].get(r, 0) for r in rids)}
            if len(rids) > 1: self._nm = self.rname[rids[0]]; self.rname[rids[0]] = self.X4['valley']
        super().bottom(c, fr)
        if fr['reg'] is not None:
            self.rcells = self._rc_backup
            for it in self.I: it['cells'] = it.pop('_c')
            if len(rids) > 1: self.rname[rids[0]] = self._nm
        X5 = self.X5; y0 = H - BOT; x0, x1 = 560, W - 330; base, topy = y0 + 285, y0 + 100
        mx = max(0.5, max(it['share'] for it in self.I) * 1.2)
        for v in (0, mx / 2, mx):   # a percent scale on the left of the bars
            yy = base - (base - topy) * v / mx; c.move_to(x0 - 12, yy); c.line_to(x0, yy); c.set_source_rgba(*NAVY, 0.5); c.set_line_width(2); c.stroke()
            self.text(c, f"{v:.1f} %".replace('.', ','), x0 - 18, yy + 9, 24, rgb=(0.35, 0.40, 0.48), align=1)
        if fr['part'] == 1:   # the facts are on screen: the chart is marked as the forecast
            c.rectangle(x0, topy - 40, x1 - x0, base - topy + 40); c.set_source_rgba(0.97, 0.975, 0.98, 0.55); c.fill()
            self.text(c, X5['fc_lbl'] + ' · ' + self.span(0).split(' · ')[0].split('–')[0] + ' – ' + f"{self.t(24):%H:%M}", (x0 + x1) / 2, (topy + base) / 2, 44, True, rgb=(0.12, 0.42, 0.40), align=0.5, halo=(1, 1, 1))


def render(args):
    L, i0, i1, path, data = args
    G = Geo(); V = np.load(data['V']); Z = np.load(data['Z']) if data.get('Z') else None
    Fi, I, life = V3.analyse(G, V, None, Z)   # NO correction by observations: they stay points
    sat = np.load(data['sat']) if data.get('sat') else None
    gfs = np.load(data['gfs']) if data.get('gfs') else None; aifs = np.load(data['aifs']) if data.get('aifs') else None
    P = Painter(G, Fi, I, life, L, dt.datetime.fromisoformat(data['start']), data['run'][L], data['facts'], sat, data.get('sat_time'), data.get('obs_time'), Z, gfs, aifs, data['mm'][L])
    P.cells_uz = data['cells_uz']; P.rcells = {int(k): v for k, v in data['rcells'].items()}; P.src4 = data['src'][L]
    seq, ov = script(G, I, data['facts']); P.ov_s = ov[2]; fr = frames_of(seq)[i0:i1]
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=1920:1080:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '23', '-maxrate', '1600k', '-bufsize', '3200k',
                            '-profile:v', 'high', '-g', '60', '-an', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                            '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', path], stdin=subprocess.PIPE)
    t0 = time.time()
    for j, f in enumerate(fr):
        S = P.frame(f); S.flush(); enc.stdin.write(bytes(S.get_data()))
        if j % 300 == 0: log(L, i0 + j, f'{(time.time() - t0) / (j + 1):.2f} s/frame')
    enc.stdin.close(); enc.wait(); return path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', required=True); ap.add_argument('--langs', default='ru,uz')
    ap.add_argument('--workers', type=int, default=2); ap.add_argument('--stills'); ap.add_argument('--prod', action='store_true', help='the working release: fog_{lang}.mp4, demo=false')
    a = ap.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); G = Geo(); D = pathlib.Path(a.data)
    meta = json.load(open(D / 'fog_meta.json')); npz = np.load(D / 'fog_fields.npz'); V = npz['V']; Z = npz['Z'] if 'Z' in npz and npz['Z'].ndim == 2 else None
    start = dt.datetime.fromisoformat(meta['start']); rl = dt.datetime.fromisoformat(meta['run_local'])
    mon = lambda L, t: (f"{t.day}-{V3.TX[L]['mon'][t.month - 1]} {t:%H:%M}" if L == 'uz' else f"{t.day} {V3.TX[L]['mon'][t.month - 1]} {t:%H:%M}")
    run = {L: V3.TX[L]['run'].format(r=mon(L, rl)) for L in V3.TX}
    fj = json.load(open(D / 'facts.json')) if (D / 'facts.json').exists() else dict(metar=[], synop=[])
    facts = fj.get('metar', []) + fj.get('synop', []); obs_time = max((o['time'] for o in facts), default=None)
    mj = json.load(open(D / 'models.json')) if (D / 'models.json').exists() else {}
    loc = lambda iso: dt.datetime.fromisoformat(iso.replace('Z', '')) + dt.timedelta(hours=5)
    mm = {}
    for L in ('ru', 'uz'):
        r = 'прогон' if L == 'ru' else 'hisob'
        mm[L] = [f"ECMWF IFS 0,1° ({r} {mon(L, rl)})"] + ([f"NOAA GFS 0,25° ({r} {mon(L, loc(mj['gfs']['run']))})"] if 'gfs' in mj else []) + \
                ([f"ECMWF AIFS 0,25°, 6 ч ({r} {mon(L, loc(mj['aifs']['run']))})" if L == 'ru' else f"ECMWF AIFS 0,25°, 6 soat ({r} {mon(L, loc(mj['aifs']['run']))})"] if 'aifs' in mj else []) + \
                ([(f"METAR/SYNOP {mon(L, loc(obs_time))}" )] if obs_time else [])
    src = {L: ('Факт: METAR (aviationweather.gov), станции Узгидромета (SYNOP), Meteosat-9 (EUMETSAT) · Прогноз: ECMWF IFS 0,1°; сравнение: NOAA GFS, ECMWF AIFS · ' if L == 'ru'
               else 'Haqiqat: METAR (aviationweather.gov), O‘zgidromet stansiyalari (SYNOP), Meteosat-9 (EUMETSAT) · Prognoz: ECMWF IFS 0,1°; taqqoslash: NOAA GFS, ECMWF AIFS · ') + NOTE[L] for L in NOTE}
    np.save(out / 'V.npy', V)
    if Z is not None: np.save(out / 'Z.npy', Z)
    Fi, I, life = V3.analyse(G, V, None, Z)
    LO, LA = np.meshgrid(LON, LAT); X, Y = G.P.transform(LO, LA); pts = np.column_stack([X.ravel(), Y.ravel()])
    cells_uz = int(sum(p.contains_points(pts).sum() for p in G.uzpaths)); rcells = {rid: int(sum(p.contains_points(pts).sum() for p in ps)) for rid, ps in G.paths.items()}
    for it in I: log('interval', it['k'], f"{it['share']:.2f}%", [(G.regions[x['r']]['name']['ru'], x['cells'], x['lv']) for x in it['regions']])
    seq, ov = script(G, I, facts); frames = frames_of(seq); n = len(frames); log(n, 'frames', round(n / FPS, 1), 's')
    gfs = str(D / 'gfs.npz') if (D / 'gfs.npz').exists() else None; aifs = str(D / 'aifs.npz') if (D / 'aifs.npz').exists() else None
    if gfs: np.save(out / 'gfs.npy', np.load(gfs)['VIS']); gfs = str(out / 'gfs.npy')
    if aifs: np.save(out / 'aifs.npy', np.load(aifs)['V']); aifs = str(out / 'aifs.npy')
    sat = str(D / 'sat.npy') if (D / 'sat.npy').exists() else None
    data = dict(V=str(out / 'V.npy'), Z=str(out / 'Z.npy') if Z is not None else None, start=start.isoformat(), run=run, cells_uz=cells_uz, rcells=rcells, facts=facts,
                sat=sat, sat_time=fj.get('sat_time'), obs_time=obs_time, gfs=gfs, aifs=aifs, mm=mm, src=src)
    if a.stills:
        for L in a.langs.split(','):
            P = Painter(G, Fi, I, life, L, start, run[L], facts, np.load(sat) if sat else None, fj.get('sat_time'), obs_time, Z,
                        np.load(gfs) if gfs else None, np.load(aifs) if aifs else None, mm[L])
            P.cells_uz = cells_uz; P.rcells = rcells; P.src4 = src[L]; P.ov_s = ov[2]
            for k in map(int, a.stills.split(',')):
                if k < n: P.frame(frames[k]).write_to_png(str(out / f'still_{L}_{k:04d}.png'))
        json.dump([dict(i=i, part=f['part'], k=f['k'], ep=f['ep']['key'] if f['ep'] else None, reg=f['reg']['r'] if f['reg'] else None) for i, f in enumerate(frames) if i % 30 == 0], open(out / 'timeline.json', 'w'))
        return
    from multiprocessing import Pool
    files = {}
    quiet = not episodes(G, I, facts)   # no forecast fog and nothing observed: a short text, no empty film
    for L in ([] if quiet else a.langs.split(',')):
        k = a.workers; cut = [n * i // k for i in range(k + 1)]; parts = [str(out / f'part_{L}_{i}.mp4') for i in range(k)]
        with Pool(k) as pool: pool.map(render, [(L, cut[i], cut[i + 1], parts[i], data) for i in range(k)])
        (out / 'list.txt').write_text(''.join(f"file '{p}'\n" for p in parts))
        name = f'fog_{L}.mp4' if a.prod else f'fog_v5_demo_{L}.mp4'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(out / 'list.txt'), '-c', 'copy', '-movflags', '+faststart', str(out / name)], check=True)
        for p in parts: os.remove(p)
        files[L] = name; log('done', L, (out / name).stat().st_size // 1024, 'KB')
    for f in ('list.txt', 'V.npy', 'Z.npy', 'gfs.npy', 'aifs.npy'): (out / f).unlink(missing_ok=True)
    info = V3.texts(G, I, life, start, meta.get('run_local'), [o for o in facts if o['kind'] in ('fog', 'mist')])
    zones = [dict(regions=[G.regions[r]['name']['ru']], first=lf['first'], last=lf['last']) for r, lf in life.items()]
    json.dump(dict(info, key=f"{start:%Y-%m-%d}_{'am' if start.hour < 14 else 'pm'}", start=start.isoformat(timespec='minutes'), demo=not a.prod, fog=bool(files), zones=zones,
                   method=meta.get('method'), files=files, version=5, facts=facts,
                   models=mj, sat_time=fj.get('sat_time'), run=meta.get('run'), run_local=meta.get('run_local'), made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')),
              open(out / 'fog.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
