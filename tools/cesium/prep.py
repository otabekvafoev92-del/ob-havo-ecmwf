"""OSMON PROFESSIONAL WEATHER GRAPHICS · CesiumJS test (branch cesium-demo): the static layers for the page, made ONCE and cached.
  python3 tools/cesium/prep.py DEM.npz LINES.json OUTDIR
  → OUTDIR/dem.bin (int16 m, rows N→S, the regular lon/lat grid of tools/live3d), dem.json (its grid),
    tex.jpg (the ground: natural colours from the heights + a soft hillshade + water; the neighbours a little paler — no paid imagery),
    lines.json (the Osmon unified borders: Uzbekistan, its regions, its neighbours)
No Cesium ion, no generated geography: open DEM tiles (SRTM and other open DEMs via AWS Terrain Tiles), Natural Earth / geoBoundaries borders."""
import json, math, pathlib, sys
import numpy as np, cv2
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'live3d')); sys.argv_saved = sys.argv; sys.argv = ['x']
import live3d as L
sys.argv = sys.argv_saved


def main():
    dem, lines, out = sys.argv[1:4]; out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    H = L.dem(dem); wm = L.water(H.shape); H[wm] = np.minimum(H[wm], H[wm].min() + 1)
    ny, nx = H.shape; dlon = L.DX / L.KX; dlat = L.DX / L.KY
    np.clip(H, -400, 8800).astype('<i2').tofile(out / 'dem.bin')
    json.dump(dict(lon0=L.LON0, lat1=L.LAT1, dlon=dlon, dlat=dlat, nx=nx, ny=ny), open(out / 'dem.json', 'w'))
    # the ground texture: natural albedo × a soft hillshade from the north-west, water blue, the neighbours a little paler
    alb = L.albedo(H, wm).astype(np.float32)
    gy, gx = np.gradient(cv2.GaussianBlur(H, (0, 0), 1.0) * 1.9, L.DX * 1000)
    az, el = math.radians(315), math.radians(42)
    sl = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy)
    hs = np.clip(np.sin(el) * np.cos(sl) + np.cos(el) * np.sin(sl) * np.cos(az - asp), 0, 1)
    shade = 0.62 + 0.48 * hs
    uz = L.country(H.shape)[..., None]
    grey = alb.mean(-1, keepdims=True); pale = (alb * 0.70 + grey * 0.30) * 0.92 + 255 * 0.08
    col = (alb * uz + pale * (1 - uz)) * np.where(wm[..., None], 1.0, shade[..., None])
    col = np.clip(col, 0, 255).astype(np.uint8)
    W = 8192 if nx > 4096 else 4096
    tex = cv2.resize(col, (W, int(W * ny / nx) // 2 * 2), interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(str(out / 'tex.jpg'), tex[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    json.dump(json.load(open(lines)), open(out / 'lines.json', 'w'), separators=(',', ':'))
    print('dem', nx, ny, 'tex', tex.shape, 'bounds', L.LON0, L.LON0 + nx * dlon, L.LAT1 - ny * dlat, L.LAT1)


if __name__ == '__main__':
    main()
