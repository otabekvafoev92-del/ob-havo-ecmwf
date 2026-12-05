"""Unit conversions and time handling. Pure numpy; every function has a test."""
import datetime as dt
import numpy as np
from zoneinfo import ZoneInfo


def k_to_c(k): return np.asarray(k, float) - 273.15
def m_to_mm(m): return np.asarray(m, float) * 1000.0
def wind_speed(u, v): return np.hypot(np.asarray(u, float), np.asarray(v, float))
def wind_dir_from(u, v):
    """Meteorological direction: where the wind blows FROM, degrees clockwise from north (0..360)."""
    return (np.degrees(np.arctan2(-np.asarray(u, float), -np.asarray(v, float))) + 360.0) % 360.0
def days_in_month(y, m): return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days


def deaccumulate(acc, times):
    """ERA5(-Land) accumulations: a value stamped 01..23 UTC is the total since 00 UTC of that day; a value stamped 00 UTC is the total of the 24 h that ENDED at 00 UTC (the previous day).
    Returns the hourly increments (same shape, axis 0 = time). Never sums an accumulated field twice."""
    acc = np.asarray(acc, float); out = np.full_like(acc, np.nan)
    hrs = np.array([t.hour for t in times])
    for i in range(len(times)):
        h = hrs[i]
        if h == 1: out[i] = acc[i]                                            # 00→01 UTC: the accumulation just started
        elif h == 0:
            if i > 0 and hrs[i - 1] == 23: out[i] = acc[i] - acc[i - 1]       # the 24 h total minus what was already counted until 23 UTC
            else: out[i] = np.nan                                             # the previous hours are missing: unknown, not invented
        else:
            out[i] = acc[i] - acc[i - 1] if i > 0 and hrs[i - 1] == h - 1 else np.nan
    return np.where(out < 0, 0.0, out)                                        # tiny negative values are numerical noise


def to_local(times_utc, tz=None):
    """UTC → the display zone, only for grouping and labels: the model's own axis is not changed."""
    from reanalysis.config.settings import TZ
    z = ZoneInfo(tz or TZ); return [t.replace(tzinfo=dt.timezone.utc).astimezone(z) for t in times_utc]


def local_days(times_utc, tz=None):
    return np.array([t.date() for t in to_local(times_utc, tz)])


def daily(values, times_utc, how, tz=None):
    """Groups hourly values (axis 0 = time) by LOCAL day. how: 'mean' | 'max' | 'min' | 'sum'. Returns (days, array). A day with missing hours gets NaN for 'sum' and 'mean'."""
    d = local_days(times_utc, tz); days = sorted(set(d)); out = []
    for day in days:
        sel = values[d == day]
        if how == 'sum': out.append(np.where(np.isnan(sel).any(0), np.nan, sel.sum(0)) if len(sel) == 24 else np.full(sel.shape[1:], np.nan))
        elif how == 'mean': out.append(sel.mean(0) if len(sel) == 24 and not np.isnan(sel).any() else np.full(sel.shape[1:], np.nan))
        elif how == 'max': out.append(np.nanmax(sel, 0))
        else: out.append(np.nanmin(sel, 0))
    return days, np.array(out)
