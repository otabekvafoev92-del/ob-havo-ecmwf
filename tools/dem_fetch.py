"""The relief of Central Asia's mountains (Uzbekistan, Kyrgyzstan, south-east Kazakhstan, Tajikistan) for the 3D mountain video:
AWS Terrain Tiles (Terrarium PNG, zoom 7, ~1 km; public, from SRTM / GMTED) → an equirectangular grid lon 58…82, lat 35.5…46.5 at 0.01°.
Usage: python tools/dem_fetch.py OUT → OUT/dem.npz (z int16 metres, lon0, lat0, d)"""
import sys, io, math, pathlib
import numpy as np, requests
from PIL import Image

Z = 7; LON0, LON1, LAT0, LAT1, D = 58.0, 82.0, 35.5, 46.5, 0.01


def tile_xy(lon, lat):
    n = 2 ** Z; x = (lon + 180) / 360 * n; y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n; return x, y


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    x0, y0 = tile_xy(LON0, LAT1); x1, y1 = tile_xy(LON1, LAT0); X0, Y0, X1, Y1 = int(x0), int(y0), int(x1), int(y1)
    big = np.zeros(((Y1 - Y0 + 1) * 256, (X1 - X0 + 1) * 256), np.float32)
    for ty in range(Y0, Y1 + 1):
        for tx in range(X0, X1 + 1):
            r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png', timeout=60); r.raise_for_status()
            a = np.asarray(Image.open(io.BytesIO(r.content)).convert('RGB'), np.float32)
            big[(ty - Y0) * 256:(ty - Y0 + 1) * 256, (tx - X0) * 256:(tx - X0 + 1) * 256] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    lons = np.arange(LON0, LON1 + 1e-9, D); lats = np.arange(LAT1, LAT0 - 1e-9, -D)
    xs = np.array([tile_xy(l, 0)[0] for l in lons]); ys = np.array([tile_xy(0, l)[1] for l in lats])
    px = ((xs - X0) * 256).clip(0, big.shape[1] - 1); py = ((ys - Y0) * 256).clip(0, big.shape[0] - 1)
    import cv2
    MX, MY = np.meshgrid(px.astype(np.float32), py.astype(np.float32)); z = cv2.remap(big, MX, MY, cv2.INTER_LINEAR)
    np.savez_compressed(out / 'dem.npz', z=np.clip(z, -500, 8000).astype(np.int16), lon0=LON0, lat0=LAT1, d=D)
    print('dem', z.shape, float(z.min()), float(z.max()))


if __name__ == '__main__':
    main()
