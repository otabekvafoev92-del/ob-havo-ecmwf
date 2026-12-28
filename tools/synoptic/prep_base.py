"""OSMON · Atmosfera tahlili — the static map layers, made once and cached (no paid imagery, nothing generated):
  python3 tools/synoptic/prep_base.py LINES.json OUTDIR
  world.jpg  4096×2048 equirectangular: open DEM tiles (AWS Terrain Tiles, Terrarium, zoom 3) coloured by height with a soft hillshade;
             the sea and the lakes from Natural Earth 1:50m (public domain)
  ca.jpg     the Central Asian close-up (40–95°E, 28–56°N) from the zoom-6 tiles, same colours; ca.json its bounds
  coast.json the Natural Earth 1:50m coastline and the big lakes (Caspian, Aral, Balkhash, Issyk-Kul …) as lon/lat lines
  lines.json the Osmon unified borders (Uzbekistan, its regions, its neighbours) — copied"""
import io, json, math, pathlib, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2, requests
UA = {'User-Agent': 'OsmonObHavo/1.0'}
NE = 'https://raw.githubusercontent.com/martynafford/natural-earth-geojson/master/50m/physical/'   # Natural Earth 1:50m (public domain) as GeoJSON


def tile(z, x, y):
    for _ in range(4):
        try:
            r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png', headers=UA, timeout=60)
            if r.ok:
                a = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32)
                return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
        except Exception: pass
    return np.zeros((256, 256), np.float32)


def merc(z, x0, x1, y0, y1):
    T = {}
    with ThreadPoolExecutor(16) as ex:
        for (x, y), a in zip([(x, y) for y in range(y0, y1) for x in range(x0, x1)], ex.map(lambda p: tile(z, *p), [(x, y) for y in range(y0, y1) for x in range(x0, x1)])): T[(x, y)] = a
    return np.vstack([np.hstack([T[(x, y)] for x in range(x0, x1)]) for y in range(y0, y1)])


def to_equi(M, z, x0, y0, lon0, lon1, lat0, lat1, W, H):
    lon = np.linspace(lon0, lon1, W, endpoint=False, dtype=np.float64); lat = np.linspace(lat1, lat0, H, dtype=np.float64)
    n = 2 ** z; X = ((lon + 180) / 360 * n - x0) * 256
    la = np.radians(np.clip(lat, -85.05, 85.05)); Y = ((1 - np.log(np.tan(la) + 1 / np.cos(la)) / math.pi) / 2 * n - y0) * 256
    mx, my = np.meshgrid(X.astype(np.float32), Y.astype(np.float32))
    return cv2.remap(M, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def colour(H, water, dpx_m):
    """a light TV palette: lowlands sand-green, uplands warm grey-brown, high mountains pale with snow; the water light blue"""
    st = [(-500, (214, 222, 196)), (0, (226, 228, 204)), (300, (232, 226, 196)), (800, (222, 208, 172)), (1600, (200, 182, 150)), (2800, (180, 166, 148)), (4000, (232, 232, 234)), (6000, (250, 250, 252))]
    H = np.where(np.isfinite(H) & (H > -450), H, 0.0)   # no-data cells (e.g. the dried Aral bed in old tiles) → sea level, never black
    out = np.zeros(H.shape + (3,), np.float32)
    for (a, ca), (b, cb) in zip(st, st[1:]):
        m = (H >= a) & (H < b); f = ((H - a) / (b - a))[m][:, None]; out[m] = np.array(ca) * (1 - f) + np.array(cb) * f
    out[H >= st[-1][0]] = st[-1][1]
    gy, gx = np.gradient(cv2.GaussianBlur(H, (0, 0), 1.2) * 2.2, dpx_m)
    sl = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy); az, el = math.radians(315), math.radians(40)
    hs = np.clip(math.sin(el) * np.cos(sl) + math.cos(el) * np.sin(sl) * np.cos(az - asp), 0, 1)
    out *= (0.70 + 0.40 * hs)[..., None]
    out[water] = (199, 222, 238)
    return np.clip(out, 0, 255).astype(np.uint8)


def raster(geo, W, H, lon0, lon1, lat0, lat1, min_area=0):
    m = np.zeros((H, W), np.uint8)
    for f in geo['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for P in polys:
            ring = np.asarray(P[0])
            if min_area and abs((ring[:-1, 0] * ring[1:, 1] - ring[1:, 0] * ring[:-1, 1]).sum() / 2) < min_area: continue
            pts = np.stack([(ring[:, 0] - lon0) / (lon1 - lon0) * W, (lat1 - ring[:, 1]) / (lat1 - lat0) * H], 1).astype(np.int32)
            cv2.fillPoly(m, [pts], 1)
    return m.astype(bool)


def main():
    lines, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    land = requests.get(NE + 'ne_50m_land.json', headers=UA, timeout=120).json(); lakes = requests.get(NE + 'ne_50m_lakes.json', headers=UA, timeout=120).json()
    coast = requests.get(NE + 'ne_50m_coastline.json', headers=UA, timeout=120).json()
    # the world
    M = merc(3, 0, 8, 0, 8); W, H = 4096, 2048
    E = to_equi(M, 3, 0, 0, -180, 180, -90, 90, W, H)
    water = ~raster(land, W, H, -180, 180, -90, 90) | raster(lakes, W, H, -180, 180, -90, 90, 0.5)
    cv2.imwrite(str(out / 'world.jpg'), colour(E, water, 40075e3 / W)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    # Central Asia close-up
    B = (40.0, 95.0, 28.0, 56.0); z = 6; n = 2 ** z
    x0, x1 = int((B[0] + 180) / 360 * n), int((B[1] + 180) / 360 * n) + 1
    yt = lambda la: int((1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2 * n)
    y0, y1 = yt(B[3]), yt(B[2]) + 1
    Mc = merc(z, x0, x1, y0, y1); Wc, Hc = 4400, 2800
    Ec = to_equi(Mc, z, x0, y0, B[0], B[1], B[2], B[3], Wc, Hc)
    wc = ~raster(land, Wc, Hc, *B) | raster(lakes, Wc, Hc, *B, 0.0)
    cv2.imwrite(str(out / 'ca.jpg'), colour(Ec, wc, (B[1] - B[0]) / Wc * 111e3 * 0.75)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    json.dump(list(B), open(out / 'ca.json', 'w'))
    CO = [[[round(p[0], 3), round(p[1], 3)] for p in (f['geometry']['coordinates'])] for f in coast['features'] if f['geometry']['type'] == 'LineString']
    for f in lakes['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for P in polys:
            ring = P[0]
            if len(ring) > 30: CO.append([[round(p[0], 3), round(p[1], 3)] for p in ring])
    json.dump(CO, open(out / 'coast.json', 'w'), separators=(',', ':'))
    json.dump(json.load(open(lines)), open(out / 'lines.json', 'w'), separators=(',', ':'))
    print('world', W, H, 'ca', Wc, Hc, 'coast lines', len(CO))


if __name__ == '__main__':
    main()
