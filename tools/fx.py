"""OSMON film helpers shared by the January outlook and the El Niño films: the relief globe (mip-mapped, cached while the camera
holds), regular-grid layers, wind particles with trails (deterministic per scene: any part of a film can be rendered alone), cairo text,
isobars with labels, arrows, local pressure centres."""
import json, math, pathlib, subprocess
import numpy as np, cv2
import cairocffi as cairo
from render import FW, FH, FPS, INK, GREY, GOLD, Cam, q5

CY = FH / 2 + 20


def ramp(t, a, b): return q5((t - a) / max(1e-6, b - a))
def seq(a): return max(0.0, 2 * a - 1)


class Globe:
    def __init__(self, base):
        base = pathlib.Path(base)
        W = cv2.imread(str(base / 'world.jpg'))[..., ::-1].copy(); CA = cv2.imread(str(base / 'ca.jpg'))[..., ::-1].copy()
        self.CAB = json.load(open(base / 'ca.json')); self.LN = json.load(open(base / 'lines.json')); self.CO = json.load(open(base / 'coast.json'))
        self.Ws, self.CAs = W.shape, CA.shape; self.WP, self.CP = self.pyr(W, 3), self.pyr(CA, 4); self.key = None

    @staticmethod
    def pyr(img, n):
        L = [img.astype(np.float32)]
        for _ in range(n): L.append(cv2.pyrDown(L[-1]))
        return L

    @staticmethod
    def tex(Lv, u, v, tpp):
        lev = max(0.0, min(len(Lv) - 1.001, math.log2(max(tpp, 1.0)))); k = int(lev); f = lev - k
        a = cv2.remap(Lv[k], u / 2 ** k, v / 2 ** k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        if f < 0.02: return a
        b = cv2.remap(Lv[k + 1], u / 2 ** (k + 1), v / 2 ** (k + 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); return a * (1 - f) + b * f

    def ground(self, C):
        """(ok mask, base image float32, lon, lat) for the camera; cached while it holds"""
        key = (round(C.l0, 7), round(C.p0, 7), round(C.R, 3))
        if key == self.key: return self.val
        lon, lat, ok, rho = C.inverse(FW, FH)
        wx = (np.mod(lon + 180, 360) / 360 * self.Ws[1]).astype(np.float32); wy = ((90 - lat) / 180 * self.Ws[0]).astype(np.float32)
        g = self.tex(self.WP, wx, wy, self.Ws[1] / (2 * math.pi * C.R)); wca = min(1.0, max(0.0, (C.R - 1500) / 900)); B = self.CAB
        if wca > 0:
            cx_ = ((lon - B[0]) / (B[1] - B[0]) * self.CAs[1]).astype(np.float32); cy_ = ((B[3] - lat) / (B[3] - B[2]) * self.CAs[0]).astype(np.float32)
            ins = ((cx_ >= 0) & (cx_ < self.CAs[1] - 1) & (cy_ >= 0) & (cy_ < self.CAs[0] - 1))[..., None]
            gc = self.tex(self.CP, cx_, cy_, self.CAs[1] / ((B[1] - B[0]) / 360 * 2 * math.pi * C.R * math.cos(math.radians(42)))); g = np.where(ins, g * (1 - wca) + gc * wca, g)
        shade = np.clip(1.08 - 0.18 * rho ** 4, 0.75, 1.05)[..., None]; ring = (np.clip(1 - np.abs(rho - 1.0) / 0.035, 0, 1) * (~ok))[..., None]
        base = np.where(ok[..., None], g * shade, np.array([231, 237, 243], np.float32)); base = base * (1 - ring * 0.6) + np.array([173, 206, 235], np.float32) * ring * 0.6
        self.key = key; self.val = (ok, base.astype(np.float32), lon.astype(np.float32), lat.astype(np.float32)); return self.val


def grid_xy(lon, lat, lat0, dlat, lon0, dlon):
    """pixel → fractional (col, row) of a regular grid whose first row is lat0 (dlat < 0 for north→south) and first column lon0"""
    gx = ((np.mod(lon - lon0, 360)) / dlon).astype(np.float32); gy = ((lat - lat0) / dlat).astype(np.float32); return gx, gy


def sample(A, lon, lat, lat0, dlat, lon0, dlon):
    gx, gy = grid_xy(np.asarray(lon, np.float32), np.asarray(lat, np.float32), lat0, dlat, lon0, dlon)
    return cv2.remap(A.astype(np.float32), gx.reshape(1, -1), gy.reshape(1, -1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()


class Particles:
    """wind particles with fading trails; the state depends only on (seed, the frame the scene starts) — warmed up silently"""
    def __init__(self, n, box, seed):
        self.n, self.box, self.rng = n, box, np.random.default_rng(seed); self.P = self.seed(n); self.trail = np.zeros((FH, FW, 4), np.float32)

    def seed(self, n):
        b = self.box; return np.stack([self.rng.uniform(b[0], b[1], n), self.rng.uniform(b[2], b[3], n), self.rng.uniform(0, 70, n)], 1).astype(np.float32)

    def step(self, C, U, V, colf, secs_per_frame, draw=True, width=1.8, decay=0.86):
        P = self.P; u, v = U(P[:, 0], P[:, 1]), V(P[:, 0], P[:, 1])
        nl = P[:, 0] + u * secs_per_frame / (111e3 * np.maximum(np.cos(np.radians(P[:, 1])), 0.2)); nb = P[:, 1] + v * secs_per_frame / 111e3
        if draw:
            X0, Y0, v0 = C.fwd(P[:, 0], P[:, 1]); X1, Y1, v1 = C.fwd(nl, nb); self.trail *= decay
            S = cairo.ImageSurface(cairo.FORMAT_ARGB32, FW, FH); c = cairo.Context(S); c.set_line_width(width); c.set_line_cap(cairo.LINE_CAP_ROUND)
            cols = colf(nl, nb)
            for i in np.where(v0 & v1)[0]:
                c.set_source_rgba(*cols[i]); c.move_to(X0[i], Y0[i]); c.line_to(X1[i], Y1[i]); c.stroke()
            S.flush(); a4 = np.ndarray((FH, FW, 4), np.uint8, S.get_data()).astype(np.float32) / 255.0; np.maximum(self.trail, a4, out=self.trail)
        P[:, 0], P[:, 1] = nl, nb; P[:, 2] += 1; b = self.box
        dead = (P[:, 2] > 80) | (P[:, 0] < b[0] - 5) | (P[:, 0] > b[1] + 5) | (P[:, 1] < b[2] - 5) | (P[:, 1] > b[3] + 5) | (np.hypot(u, v) < 0.3)
        P[dead] = self.seed(int(dead.sum()))

    def over(self, bgra, a):
        al = self.trail[..., 3:4] * a; bgra[..., :3] = np.clip(bgra[..., :3].astype(np.float32) * (1 - al) + self.trail[..., :3] * 255 * a, 0, 255).astype(np.uint8)


class Draw:
    def __init__(self, bgra, C):
        self.S = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); self.c = cairo.Context(self.S); self.C = C
        self.c.set_line_join(cairo.LINE_JOIN_ROUND); self.c.set_line_cap(cairo.LINE_CAP_ROUND)

    def done(self): self.S.flush(); del self.c; del self.S

    def font(self, sz, b=True): self.c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if b else cairo.FONT_WEIGHT_NORMAL); self.c.set_font_size(sz)

    def width(self, s, sz, b=True): self.font(sz, b); return self.c.text_extents(s)[4]

    def text(self, s, x, y, sz, col, b=True, al='l', a=1.0):
        c = self.c; self.font(sz, b); e = c.text_extents(s); xx = x if al == 'l' else x - e[4] if al == 'r' else x - e[4] / 2; c.move_to(xx, y); c.set_source_rgba(*col, a); c.show_text(s); return e[4]

    def halo(self, s, x, y, sz, col, a=1.0, al='c', hw=6):
        c = self.c; self.font(sz, True); e = c.text_extents(s); xx = x - e[4] / 2 if al == 'c' else x - e[4] if al == 'r' else x
        c.move_to(xx, y); c.text_path(s); c.set_source_rgba(1, 1, 1, 0.92 * a); c.set_line_width(hw); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill(); return e[4]

    def rr(self, x, y, w, h, r):
        c = self.c; c.new_path(); c.arc(x + w - r, y + r, r, -1.571, 0); c.arc(x + w - r, y + h - r, r, 0, 1.571); c.arc(x + r, y + h - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path()

    def panel(self, x, y, w, h, a, accent=GOLD, r=18):
        c = self.c; self.rr(x, y, w, h, r); c.set_source_rgba(1, 1, 1, 0.95 * a); c.fill()
        if accent: self.rr(x, y, 9, h, 4); c.set_source_rgba(*accent, a); c.fill()

    def poly(self, pts, col, w):
        a_ = np.asarray(pts, np.float64)
        if not len(a_): return
        Xs, Ys, vis = self.C.fwd(a_[:, 0], a_[:, 1]); st = False; c = self.c
        for x_, y_, v_ in zip(Xs, Ys, vis):
            if not v_ or not (-300 < x_ < FW + 300 and -300 < y_ < FH + 300): st = False; continue
            (c.line_to if st else c.move_to)(x_, y_); st = True
        c.set_source_rgba(*col); c.set_line_width(w); c.stroke()

    def borders(self, G, zoom_w=1.0):
        for l in G.CO: self.poly(l, (0.36, 0.48, 0.60, 0.55), 1.0)
        for key_, col, w in (('nb', (0.52, 0.57, 0.62, 0.8), 1.1), ('adm1', (1, 1, 1, 0.6 * zoom_w), 1.0), ('state', (*GOLD, 1.0), 1.8 + 1.2 * zoom_w)):
            if col[3] <= 0.01: continue
            for l in G.LN[key_]: self.poly([(l[i] / 1000, l[i + 1] / 1000) for i in range(0, len(l), 2)], col, w)

    def screen(self, pts):
        a_ = np.asarray(pts, np.float64); Xs, Ys, vis = self.C.fwd(a_[:, 0], a_[:, 1]); return [(x_, y_) for x_, y_, v_ in zip(Xs, Ys, vis) if v_]

    def arrow(self, pts, col, a, w=12, grow=1.0):
        Pp = self.screen(pts); c = self.c
        if len(Pp) < 2 or a <= 0.01: return None
        L = np.concatenate([[0], np.cumsum(np.hypot(np.diff([p[0] for p in Pp]), np.diff([p[1] for p in Pp])))]); Q = [p for p, l_ in zip(Pp, L) if l_ <= grow * L[-1] + 1e-6]
        if len(Q) < 2: return None
        for wd, cc, al in ((w + 10, (1, 1, 1), 0.85), (w, col, 1.0)):
            c.move_to(*Q[0])
            for q in Q[1:]: c.line_to(*q)
            c.set_source_rgba(*cc, al * a); c.set_line_width(wd); c.stroke()
        (x1, y1), (x2, y2) = Q[max(0, len(Q) - 4)], Q[-1]; ang = math.atan2(y2 - y1, x2 - x1); hs = 2.4 * w
        c.move_to(x2 + hs * math.cos(ang), y2 + hs * math.sin(ang)); c.line_to(x2 + 0.8 * hs * math.cos(ang + 2.4), y2 + 0.8 * hs * math.sin(ang + 2.4)); c.line_to(x2 + 0.8 * hs * math.cos(ang - 2.4), y2 + 0.8 * hs * math.sin(ang - 2.4)); c.close_path()
        c.set_source_rgba(1, 1, 1, 0.9 * a); c.set_line_width(5); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill(); return Q

    def isobars(self, M, lat0, dlat, lon0, dlon, a, levels=range(984, 1068, 4), labels=True):
        import contourpy
        gen = contourpy.contour_generator(z=M, name='serial'); placed = []
        for lev in levels:
            for seg in gen.lines(lev):
                if len(seg) < 8: continue
                ll = np.stack([lon0 + seg[:, 0] * dlon, lat0 + seg[:, 1] * dlat], 1); self.poly(ll, (0.18, 0.25, 0.34, (0.62 if lev % 8 == 0 else 0.36) * a), 1.6 if lev % 8 == 0 else 1.0)
                if not labels or lev % 8: continue
                Xs, Ys, vis = self.C.fwd(ll[:, 0], ll[:, 1])
                for ax in (FW * 0.22, FW * 0.46, FW * 0.70):
                    cr = np.where(vis[:-1] & vis[1:] & ((Xs[:-1] - ax) * (Xs[1:] - ax) < 0))[0]
                    for i in cr[:1]:
                        yv = Ys[i] + (ax - Xs[i]) / (Xs[i + 1] - Xs[i]) * (Ys[i + 1] - Ys[i])
                        if 240 < yv < FH - 170 and not any(abs(px - ax) < 90 and abs(py - yv) < 34 for px, py in placed): placed.append((ax, yv)); self.halo(f"{lev}", ax, yv + 7, 19, (0.16, 0.22, 0.30), a, hw=5)


def centres(M, lat0, dlat, lon0, dlon, box, kind, depth=3.0, rad=8):
    """local pressure extremes (hPa) inside box (lon0, lon1, lat0, lat1) standing out ≥ depth from a ring of ~rad grid steps"""
    from scipy.ndimage import maximum_filter, minimum_filter, uniform_filter
    Ms = uniform_filter(M, 3); f = maximum_filter if kind == 'H' else minimum_filter; ext = (Ms == f(Ms, size=2 * rad + 1))
    ring = uniform_filter(Ms, 2 * rad + 1); out = []
    for r, c in zip(*np.where(ext)):
        lat = lat0 + r * dlat; lon = lon0 + c * dlon
        if not (box[0] <= lon <= box[1] and box[2] <= lat <= box[3]): continue
        d = (Ms[r, c] - ring[r, c]) * (1 if kind == 'H' else -1)
        if d >= depth: out.append((float(lon), float(lat), float(M[r, c]), float(d)))
    out.sort(key=lambda x: -x[3]); keep = []
    for o in out:
        if all(math.hypot((o[0] - k[0]) * math.cos(math.radians(o[1])), o[1] - k[1]) > 12 for k in keep): keep.append(o)
    return keep


def encoder(out):
    return subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                             '-crf', '23', '-g', '60', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', str(out.with_suffix('.tmp.mp4'))], stdin=subprocess.PIPE)
