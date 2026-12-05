import sys, pathlib, json, datetime as dt, tempfile
import numpy as np, pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
from shapely.geometry import box
from reanalysis.processing import units as U, pipeline as PL
from reanalysis.aggregation.area import weights, wmean, to_pm180
from reanalysis.statistics.month import month_stats, classify_t, classify_p
from reanalysis.download import fetch as DL
from reanalysis.cache import store
from reanalysis.texts import build as TB
from reanalysis.texts.dictionary import DISCLAIMER, G
from reanalysis.jobs import run_month as RM


def T(*a): return dt.datetime(*a)


def test_units():
    assert U.k_to_c(273.15) == 0 and abs(U.k_to_c(300) - 26.85) < 1e-9
    assert U.m_to_mm(0.0012) == pytest.approx(1.2)
    assert U.wind_speed(3, 4) == 5
    assert U.wind_dir_from(0, -5) == pytest.approx(0)        # southward wind blows FROM the north
    assert U.wind_dir_from(-5, 0) == pytest.approx(90)       # westward wind blows FROM the east


def test_leap_year():
    assert U.days_in_month(2024, 2) == 29 and U.days_in_month(2026, 2) == 28 and U.days_in_month(2026, 12) == 31 and len(PL.month_days(2024, 2)) == 29


def test_deaccumulate_era5_convention():
    times = [T(2026, 11, 1, h) for h in range(1, 24)] + [T(2026, 11, 2, 0)]
    acc = np.cumsum(np.ones(24))                   # 1 mm every hour; the 00 UTC stamp is the 24 h total = 24
    inc = U.deaccumulate(acc, times)
    assert np.allclose(inc, 1.0) and inc.sum() == pytest.approx(24)


def test_deaccumulate_gap_is_nan_not_invented():
    times = [T(2026, 11, 1, 1), T(2026, 11, 1, 5)]
    inc = U.deaccumulate(np.array([1.0, 5.0]), times)
    assert inc[0] == 1.0 and np.isnan(inc[1])


def test_local_day_tashkent():
    # 20:00 UTC on 30 Nov is already 01:00 on 1 Dec in Tashkent (UTC+5)
    t = [T(2026, 11, 30, 20)]; assert U.local_days(t)[0] == dt.date(2026, 12, 1)
    days, v = U.daily(np.array([1.0]), t, 'mean'); assert days[0] == dt.date(2026, 12, 1)


def test_weights_share_and_normalised():
    lats = np.array([40.0, 40.1]); lons = np.array([60.0, 60.1])
    W = weights(box(60.0, 40.0, 60.1, 40.05), lats, lons)    # the polygon is the lower half of the cells' span: only the first lat row and half of cells
    assert W.sum() == pytest.approx(1.0) and W[1].sum() < W[0].sum()


def test_wmean_ignores_nan_and_empty():
    W = np.array([[0.5, 0.5]]); assert wmean(np.array([[2.0, np.nan]]), W) == 2.0
    assert np.isnan(wmean(np.array([[np.nan, np.nan]]), W))


def test_lon_convention():
    assert list(to_pm180([10, 190, 359.9])) == [10, -170, pytest.approx(-0.1)]


def _norm(t=5.0, p=20.0): return dict(t=t, p=p)


def test_anomaly_and_percent():
    d = [str(dt.date(2026, 11, i + 1)) for i in range(3)]
    s = month_stats(d, [6, 7, 8], [3, 4, 5], [9, 10, 11], [1, 0, 3], _norm(5, 8))
    assert s['t_anom'] == pytest.approx(2.0) and s['p_total'] == 4 and s['p_pct'] == pytest.approx(50) and s['wet_days'] == 2 and s['warmest']['date'] == d[2]


def test_zero_normal_never_gives_percent():
    s = month_stats(['2026-07-01'], [30], [20], [40], [3.0], _norm(30, 0.0))
    assert s['p_pct'] is None and s['p_dev'] == 3.0 and classify_p(None, 3.0) == 'near'


def test_missing_day_counted():
    s = month_stats(['a', 'b', 'c'], [1, np.nan, 3], [0, np.nan, 2], [2, np.nan, 4], [1, np.nan, 1], _norm(1, 5))
    assert s['n_days'] == 3 and s['n_days_t'] == 2 and s['t_mean'] == 2.0


def test_no_normal_no_anomaly():
    s = month_stats(['a'], [1], [0], [2], [1], None); assert s['t_anom'] is None and s['p_pct'] is None and classify_t(None) is None


def test_classes():
    assert classify_t(0.2) == 'near' and classify_t(1.5) == 'warm' and classify_t(-1.5) == 'cold'
    assert classify_p(50, None) == 'less' and classify_p(150, None) == 'more' and classify_p(100, None) == 'near'


def test_corrupt_file_rejected():
    d = pathlib.Path(tempfile.mkdtemp()); f = d / 'x.nc'
    def bad(out_path): pathlib.Path(out_path).write_bytes(b'not a netcdf')
    with pytest.raises(Exception): DL.download(bad, f, tries=2, pause=0)
    assert not f.exists()


def test_repeated_download_reuses_good_file():
    import xarray as xr
    d = pathlib.Path(tempfile.mkdtemp()); f = d / 'ok.nc'; calls = []
    def good(out_path):
        calls.append(1); xr.Dataset({'t2m': (('time',), [1.0]), 'tp': (('time',), [0.0])}, coords={'time': [np.datetime64('2026-11-01')]}).to_netcdf(out_path)
    DL.download(good, f, tries=1, pause=0); DL.download(good, f, tries=1, pause=0)
    assert len(calls) == 1


def test_cache_roundtrip():
    d = tempfile.mkdtemp(); store.put(d, 'k', dict(a=1)); assert store.get(d, 'k')['a'] == 1 and store.get(d, 'none') is None


def test_availability_gate():
    ok, la = RM.available(2026, 11, today=dt.date(2026, 12, 7)); assert ok
    ok, la = RM.available(2026, 11, today=dt.date(2026, 12, 6)); assert not ok          # data are ~5 days behind: the month is not closed yet
    assert RM.last_full_month(dt.date(2026, 12, 6)) == (2026, 11) and RM.last_full_month(dt.date(2027, 1, 3)) == (2026, 12)


@pytest.fixture(scope='module')
def demo():
    out = tempfile.mkdtemp(); cache = tempfile.mkdtemp()
    r = RM.run(out, 2026, 11, use_fixture=True, cache_dir=cache, today=dt.date(2026, 12, 6)); assert r['status'] == 'ok'
    return pathlib.Path(out)


def test_outputs_exist_and_marked_synthetic(demo):
    idx = json.loads((demo / 'index.json').read_text()); assert idx['synthetic'] is True and len(idx['territories']) == 15
    uz = json.loads((demo / 'UZ.json').read_text()); assert uz['synthetic'] and uz['complete'] and uz['normal']['period'] == '1991–2020' and len(uz['daily']) == 30
    for l in ('ru', 'uz', 'en'):
        for k in (f'chart_{l}', f'map_t_{l}', f'map_p_{l}'): assert (demo / uz['images'][k]).stat().st_size > 20000
    assert (demo / 'R0_chart_uz.png').exists()


def test_texts_three_languages(demo):
    uz = json.loads((demo / 'UZ.json').read_text())
    for l in ('ru', 'uz', 'en'):
        full = uz['texts'][l]['full']; assert DISCLAIMER[l] in full and len(uz['texts'][l]['short']) < 1024
        assert '1991–2020' in full and 'ERA5-Land' in full
    assert 'ТЕСТОВЫЕ' in uz['texts']['ru']['full'] and 'SINOV' in uz['texts']['uz']['full'] and 'TEST DATA' in uz['texts']['en']['full']
    assert 'Viloyatlar' not in uz['texts']['ru']['full']


def test_disclaimer_exact_russian():
    assert DISCLAIMER['ru'] == 'Реанализ восстанавливает состояние атмосферы, объединяя метеорологические наблюдения и расчёты численной модели. Поэтому значения могут отличаться от данных отдельных метеостанций.'


def test_no_causes_or_records_claimed(demo):
    for l in ('ru', 'uz', 'en'):
        c = json.loads((demo / 'UZ.json').read_text())['texts'][l]['conclusion'].lower()
        for bad in ('рекорд', 'из-за', 'вследствие', 'record', 'because', 'rekord'): assert bad not in c


def test_long_region_name_in_map(demo):
    from reanalysis.boundaries import uz
    regs = uz.load(); assert max(len(r['name']['ru']) for r in regs) < 40 and (demo / 'UZ_map_t_ru.png').exists()


def test_synthetic_never_published():
    import subprocess
    p = subprocess.run([sys.executable, '-m', 'reanalysis.jobs.run_month', str(pathlib.Path(tempfile.mkdtemp()) / 'publish'), '--fixture', '--month', '2026-11'], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode != 0 and 'refusing' in (p.stderr + p.stdout)


def test_not_available_returns_status():
    r = RM.run(tempfile.mkdtemp(), 2026, 11, use_fixture=False, today=dt.date(2026, 12, 2), cache_dir=tempfile.mkdtemp()); assert r['status'] == 'not_available'


