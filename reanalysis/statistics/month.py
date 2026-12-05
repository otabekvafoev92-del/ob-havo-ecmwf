"""The numbers of one month for one territory. Formulas (all in the README):
  anomaly = fact − normal;   % of normal = fact / normal × 100  (only when the normal ≥ NEAR_ZERO_NORMAL_MM, else the absolute deviation in mm);
  wet day = area-mean precipitation ≥ WET_DAY_MM;   warmest / coldest day = by the daily mean temperature of the territory."""
import numpy as np
from reanalysis.config import settings as S


def month_stats(days, t_mean, t_min, t_max, p_day, normal):
    """days: local dates; t_*: daily area-means (°C); p_day: daily area-mean precipitation (mm); normal: {'t','p'} for this month and territory."""
    days = list(days); t = np.asarray(t_mean, float); p = np.asarray(p_day, float)
    ok_t, ok_p = np.isfinite(t), np.isfinite(p); n = len(days)
    st = dict(n_days=n, n_days_t=int(ok_t.sum()), n_days_p=int(ok_p.sum()))
    st['t_mean'] = float(np.nanmean(t)) if ok_t.any() else None
    st['t_norm'] = normal.get('t') if normal else None
    st['t_anom'] = (st['t_mean'] - st['t_norm']) if st['t_mean'] is not None and st['t_norm'] is not None else None
    if ok_t.any():
        iw, ic = int(np.nanargmax(t)), int(np.nanargmin(t)); st['warmest'] = dict(date=str(days[iw]), value=float(t[iw])); st['coldest'] = dict(date=str(days[ic]), value=float(t[ic]))
        st['tmax_abs'] = float(np.nanmax(np.asarray(t_max, float))); st['tmin_abs'] = float(np.nanmin(np.asarray(t_min, float)))
    st['p_total'] = float(np.nansum(p)) if ok_p.all() else (float(np.nansum(p)) if ok_p.any() else None)
    st['p_norm'] = normal.get('p') if normal else None
    st.update(p_pct=None, p_dev=None)
    if st['p_total'] is not None and st['p_norm'] is not None:
        st['p_dev'] = st['p_total'] - st['p_norm']
        if st['p_norm'] >= S.NEAR_ZERO_NORMAL_MM: st['p_pct'] = st['p_total'] / st['p_norm'] * 100.0     # near-zero normals never give a misleading percentage
    if ok_p.any():
        im = int(np.nanargmax(p)); st['p_max_day'] = dict(date=str(days[im]), value=float(p[im])); st['wet_days'] = int((p[ok_p] >= S.WET_DAY_MM).sum()); st['dry_days'] = int((p[ok_p] < S.WET_DAY_MM).sum())
    return st


def classify_t(anom):
    if anom is None: return None
    return 'near' if abs(anom) < S.ANOMALY_NEUTRAL_C else ('warm' if anom > 0 else 'cold')


def classify_p(pct, dev):
    if pct is None: return None if dev is None else ('more' if dev > 5 else 'less' if dev < -5 else 'near')
    lo, hi = S.PRECIP_NEUTRAL_PCT; return 'near' if lo <= pct <= hi else ('more' if pct > hi else 'less')
