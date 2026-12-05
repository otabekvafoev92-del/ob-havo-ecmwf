"""Safe downloading: a lock against two downloads of the same file, retries with a pause, an integrity check, and an atomic replace (a half-downloaded file never takes the place of a good one)."""
import os, time, pathlib, contextlib


class Corrupt(RuntimeError): pass


@contextlib.contextmanager
def lock(path):
    p = pathlib.Path(str(path) + '.lock'); p.parent.mkdir(parents=True, exist_ok=True)
    try: fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    except FileExistsError:
        if time.time() - p.stat().st_mtime < 3600: raise RuntimeError(f'already downloading: {path}')   # a lock older than an hour is a dead job: taken over
        p.unlink(); fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    try: yield
    finally: p.unlink(missing_ok=True)


def check_netcdf(path, need=('t2m', 'tp'), min_times=1):
    import xarray as xr
    try:
        with xr.open_dataset(path) as ds:
            names = set(ds.data_vars); ok = all(n in names for n in need) and (('time' in ds.dims) or ('valid_time' in ds.dims))
            n = ds.sizes.get('time', ds.sizes.get('valid_time', 0))
            if not ok or n < min_times: raise Corrupt(f'{path}: variables {sorted(names)}, steps {n}')
            ds.isel(**{('time' if 'time' in ds.dims else 'valid_time'): 0}).load()                # forces a real read of the data
    except Corrupt: raise
    except Exception as e: raise Corrupt(f'{path}: {e}')
    return True


def download(fetch, dest, check=check_netcdf, tries=3, pause=30, **kw):
    """fetch(out_path=...) → file. Verified file → atomically renamed to dest; a good existing dest is reused (no second download)."""
    dest = pathlib.Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        try:
            if check(dest, **kw): return dest
        except Corrupt: dest.unlink()
    with lock(dest):
        last = None
        for k in range(tries):
            tmp = dest.with_name('.' + dest.name + '.part')
            try:
                fetch(out_path=tmp)
                check(tmp, **kw); os.replace(tmp, dest); return dest
            except Exception as e:
                last = e; tmp.unlink(missing_ok=True)
                if k < tries - 1 and pause: time.sleep(pause * (k + 1))
        raise RuntimeError(f'download failed after {tries} tries: {last}')
