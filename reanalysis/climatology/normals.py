"""The climatological normal 1991–2020 of ERA5-Land, per calendar month, area-averaged per territory. Built once from the monthly-means dataset and cached; never mixed with another dataset."""
import json, pathlib, numpy as np
from reanalysis.config import settings as S
from reanalysis.processing.units import k_to_c, m_to_mm, days_in_month
from reanalysis.aggregation.area import wmean


def month_normal(ds_monthly, month, weights_by_territory):
    """ds_monthly: time = the years of the base period, t2m (K, mean), tp (m/day, mean daily total). Returns {territory: {'t': °C, 'p': mm per month, 'years': n}}.
    Precipitation: the mean daily total × the number of days of THAT year's month (leap Februaries are right), then averaged over the years."""
    years = [int(str(t)[:4]) for t in ds_monthly['time'].values]; out = {}
    for tid, W in weights_by_territory.items():
        T = wmean(k_to_c(ds_monthly['t2m'].values), W)
        P = wmean(m_to_mm(ds_monthly['tp'].values), W) * np.array([days_in_month(y, month) for y in years])
        out[tid] = dict(t=float(np.nanmean(T)), p=float(np.nanmean(P)), years=int(np.isfinite(T).sum()))
    return out


def complete_base(n_years): return n_years >= S.NORMAL_PERIOD[1] - S.NORMAL_PERIOD[0] + 1


def save(path, normals, source, month): pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(path).write_text(json.dumps(dict(period=f'{S.NORMAL_PERIOD[0]}–{S.NORMAL_PERIOD[1]}', source=source, month=month, normals=normals), ensure_ascii=False, indent=1), encoding='utf-8')
def load(path): return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
