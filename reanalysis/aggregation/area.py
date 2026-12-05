"""Area-weighted mean of a field over a polygon. A cell counts by the share of it that lies inside the polygon (not by its centre) and by cos(latitude) — the cell's real area shrinks to the north."""
import numpy as np
from shapely.geometry import box
from shapely.prepared import prep


def cell_edges(centres):
    c = np.asarray(centres, float); d = np.diff(c).mean() if len(c) > 1 else 0.1
    return c - d / 2, c + d / 2


def weights(geom, lats, lons):
    """(nlat, nlon) weights, normalised to sum 1; 0 outside the polygon. lats/lons are the cell centres (any order, any longitude convention already converted to −180..180)."""
    la0, la1 = cell_edges(lats); lo0, lo1 = cell_edges(lons); W = np.zeros((len(lats), len(lons))); pg = prep(geom); minx, miny, maxx, maxy = geom.bounds
    for i in range(len(lats)):
        a, b = sorted((la0[i], la1[i]))
        if b < miny or a > maxy: continue
        for j in range(len(lons)):
            c, d = sorted((lo0[j], lo1[j]))
            if d < minx or c > maxx: continue
            cell = box(c, a, d, b)
            if pg.intersects(cell):
                share = geom.intersection(cell).area / cell.area
                W[i, j] = share * np.cos(np.radians(lats[i]))
    s = W.sum()
    return W / s if s > 0 else W


def to_pm180(lons):
    """ERA5 longitudes may be 0..360: convert to −180..180 (the order of the array is kept)."""
    l = np.asarray(lons, float); return np.where(l > 180, l - 360, l)


def wmean(field, W):
    """Weighted mean over the last two axes with NaN cells (sea / missing) dropped and the weights renormalised. field: (..., nlat, nlon)."""
    f = np.asarray(field, float); m = np.isfinite(f); w = np.where(m, W, 0.0); s = w.sum((-2, -1))
    num = np.nansum(np.where(m, f, 0.0) * w, (-2, -1))
    return np.where(s > 0, num / np.where(s > 0, s, 1), np.nan)
