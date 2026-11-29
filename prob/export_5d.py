"""Packs the 15-day multimodel forecast for the 3D globe's "5D" layer: one small RGB PNG per 6-hour window.
(no alpha channel: browsers would premultiply it away)
  R = precipitation probability (0–100 % → 0–250)  [and w###.png: the 10 m wind, R = u, G = v; B = sea-level pressure]
    G = temperature ((°C + 60) × 2, −60…+67 °C)   B = cloud cover (0–1 → 0–250)
The globe raises the probability into relief, colours it rain/snow by temperature, floats clouds above and
blends between windows in time — lon, lat, height, time and colour: "5D".
Usage: python3 prob/export_5d.py prob.npz wx.npz site/prob/d5"""
import json, pathlib, sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render as Rn


def main():
    npz, wx, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
    D = Rn.load(npz); P, models, members = Rn.probability(D)
    W = Rn.load_wx_npz(D, wx) if wx and pathlib.Path(wx).exists() else {'T': None, 'C': None}
    g = D['grid'].item() if hasattr(D['grid'], 'item') else D['grid']
    steps = [int(s) for s in D['steps']]; wind = False
    for i, s in enumerate(steps):
        p = gaussian_filter(np.nan_to_num(P[i]).astype(np.float32), 0.8)
        T = W['T'][i] if W['T'] is not None else np.full_like(p, 10)
        C = W['C'][i] if W['C'] is not None else np.zeros_like(p)
        T = np.where(np.isfinite(T), T, 10); C = np.where(np.isfinite(C), C, 0)
        rgba = np.stack([np.clip(p * 2.5, 0, 250), np.clip((T + 60) * 2, 0, 255), np.clip(gaussian_filter(C, 0.8) * 250, 0, 250)], -1)
        Image.fromarray(np.round(rgba).astype(np.uint8), 'RGB').save(out / f's{s:03d}.png', optimize=True)
        if W.get('U') is not None and np.isfinite(W['U'][i]).any():  # the 10 m wind for the live map's moving streaks: R = u, G = v ((m/s + 40) × 3.1875, −40…+40 m/s)
            U = np.where(np.isfinite(W['U'][i]), W['U'][i], 0); V = np.where(np.isfinite(W['V'][i]), W['V'][i], 0)
            Pp = W.get('P')[i] if W.get('P') is not None else None  # B = sea-level pressure ((hPa − 950) × 2, 950…1077 hPa; 0 = none)
            Pb = np.where(np.isfinite(Pp), np.clip((Pp - 950) * 2, 1, 255), 0) if Pp is not None else np.zeros_like(U)
            uv = np.stack([np.clip((U + 40) * 3.1875, 0, 255), np.clip((V + 40) * 3.1875, 0, 255), Pb], -1)
            Image.fromarray(np.round(uv).astype(np.uint8), 'RGB').save(out / f'w{s:03d}.png', optimize=True); wind = True
    json.dump({'run': D['run'], 'steps': steps, 'lon0': float(g['lon0']), 'lat0': float(g['lat0']), 'd': float(g['d']), 'W': int(g['W']), 'H': int(g['H']),
               'win': [int(x) for x in D['win']], 'wind': wind, 'models': models, 'members': members}, open(out / 'index.json', 'w'))
    print('5D', len(steps), 'windows →', out)


if __name__ == '__main__':
    main()
